import json
import math
import re
import openai

import dateparser
import arrow
import phonenumbers
from phonenumbers import PhoneNumberType

from utils.w2n import tokens2numbers
from utils.humanize_arrow import humanize_arrow
import logging
import numpy as np
from nlp.dictionary import Dictionary
from langid.langid import LanguageIdentifier, model
from typing import Optional, Tuple, List, Dict, Union
from collections import defaultdict, OrderedDict

from utils.llm_functions import oscar_answer_question, produce_completion_context, get_best_intent_from_embedding, get_best_intent_from_bayes, produce_windows


class Extractor:
    """

    DEMO:

    * First name
    * date
    * period of time (eg "Domani pomeriggio" => datetime, range)

    ADVANCED, WITH INTENTS:

    It returns the intent of a sentence. Intents are defined through rules, which
    analyze the entities extracted.

    Examples on how to extract more information:

    * extract daytime if there
    * if or(prenotare, riservare, prenotazione) then intent=booking, score=0.9,
        necessary_variables=business, datetime.

        Say datetime is there, business is not.

        Ask for business and look in the db. If there:
        - if business_type == "56.10.11" /* (Ristorazione con somministrazione)*/
            then    necessary_variables=and(datetime). Try to extract one of the following:

                n_people, products, service_type

            if n_people then service_type = in_house
            if products then service_type = or(take_away, delivery)

        - if business_type == "56.10.30"  /* (Gelaterie e pasticcerie) */
            then as above with service_type = {take_away, delivery}
        - if business_type == "96.02.??"  /* (Servizi dei parrucchieri e di altri trattamenti estetici)*/
            then  service_type=in_house and necessary_variables={datetime}

    """
    def __init__(self,
                 logger_level,
                 supported_languages: list,
                 name_file_prefix: str,
                 training_data: dict,
                 allowed_sectors: dict,
                 oscar_qa_df_dict: dict,
                 oscar_questions_embeddings_dict: dict,
                 oscar_use_openai_completion: bool,
                 oscar_instructions: Optional[str],
                 completions_model: str,
                 embedding_model: str,
                 embedding_threshold: float,
                 word_windows_width: int,
                 word_windows_step: int,
                 min_ngrams: int = 2,
                 max_ngrams: int = 4,
                 probability_threshold: float = 0.5,
                 bayes_pattern_matching: bool = False  # if True bayes does not compute probabilities but instead looks at ngrams' presence
                 ):

        self.logger = logging.getLogger('Extractor')
        self.logger.setLevel(logger_level)
        self.logger_level = logger_level
        ch = logging.StreamHandler()
        ch.setLevel(logging.DEBUG)
        formatter = logging.Formatter('%(levelname)s:   %(message)s') #   -    %(asctime)s')
        ch.setFormatter(formatter)
        self.logger.addHandler(ch)
        self.logger.debug("Extractor: instantiated.")

        # Default variables:
        self.round_to_minutes = 5
        self.day = (9, 0, 0)  # from 9am, but time_range=0 bc we don't accept this time -too broad
        self.morning = (9, 0, 4*60)  # dalle 09:00 alle 13:00 (+4 ore)
        self.lunch = (12, 30, 2.5*60)
        self.afternoon = (15, 0, 4*60)
        self.evening = (19, 30, 4*60)
        self.night = (21, 0, 3*60)
        self.exact_time_timerange = 15  # "Alle 5 e mezza" => (17, 30, 15)
        self.am_pm = ""
        self.humanized_today = ""
        self.humanized_now = ""

        self.dictionary = Dictionary()
        self.entities_accepted = {"OSCAR",
                                  "FIRST_NAME",
                                  "FIRST_NAME_LONG_TEXT",
                                  "DATETIME",
                                  "TIME",
                                  "PEOPLE_NUMBER",
                                  "PHONE_NUMBER",
                                  "INTENT",
                                  "SMART_INTENT",
                                  "NONE"}

        self.phone_types = {PhoneNumberType.MOBILE: "mobile", PhoneNumberType.FIXED_LINE: "fixed_line",
                            PhoneNumberType.PERSONAL_NUMBER: "personal_number", PhoneNumberType.PAGER: "pager",
                            PhoneNumberType.PREMIUM_RATE: "premium_rate", PhoneNumberType.SHARED_COST: "shared_cost",
                            PhoneNumberType.TOLL_FREE: "toll_free", PhoneNumberType.UAN: "uan",
                            PhoneNumberType.UNKNOWN: "unknown", PhoneNumberType.VOIP: "voip"}

        # DELETE self.intent_training_data = intent_training_data
        self.training_data = training_data

        self.allowed_sectors_per_intent = allowed_sectors
        self.allowed_intents_per_sector = {}
        for intent, sectors in self.allowed_sectors_per_intent.items():
            for sector in sectors:
                self.allowed_intents_per_sector.setdefault(sector, []).append(intent)

        self.oscar_use_openai_completion = oscar_use_openai_completion
        self.oscar_instructions = oscar_instructions
        self.oscar_questions_embeddings_dict = oscar_questions_embeddings_dict
        self.oscar_qa_df_dict = oscar_qa_df_dict
        self.completions_model = completions_model
        self.embedding_model = embedding_model
        self.embedding_threshold = embedding_threshold
        self.word_windows_width = word_windows_width
        self.word_windows_step = word_windows_step

        self.identifier = LanguageIdentifier.from_modelstring(model, norm_probs=True)
        # From https://github.com/philipperemy/name-dataset
        firstname_file = name_file_prefix + ".all.txt"
        with open(firstname_file) as f:
            self.first_names_all = set([n.lower() for n in f.read().split("\n")])
            self.logger.info(f"Imported {len(self.first_names_all)} global names.")

        self.first_names_lang = {}
        for l in supported_languages:
            with open(f"{name_file_prefix}.{l}.txt") as f:
                self.first_names_lang[l] = set([w.lower() for w in f.read().split("\n")])
                self.logger.info(f"Imported {len(self.first_names_lang[l])} '{l}' names.")

        # Computed in _preprocess_intent_ngrams: for each ngram, what's the
        # prob for each intent
        self.probabilities_language_ngram_intent: Dict[str, Dict[str, Dict[str, float]]] = {}
        # for computing rough similarity
        self.ngram_tuple_intent = {}
        self.min_ngrams = min_ngrams
        self.max_ngrams = max_ngrams
        self.probability_threshold = probability_threshold
        self.bayes_pattern_matching = bayes_pattern_matching

        # Each intent starts with intents_sentences_baseline in the counting of sentences
        self.intents_sentences_baseline = 0
        self.bayes_language_biz_intents_dict = {}
        for l in self.training_data.keys():
            if self.training_data.get(l) is not None:
                df = self.training_data.get(l)
                bayes_df = df[(df["extraction_type"] == "__BAYES__")]

                self.bayes_language_biz_intents_dict[l] = bayes_df.groupby("business_id")["intent_name"].apply(list).to_dict()

                bayes_training_data = bayes_df.groupby('intent_name')['sentence'].apply(list).to_dict()

                self.probabilities_language_ngram_intent[l], self.ngram_tuple_intent[l] = self._preprocess_intent_ngrams(
                    intent_sentences=bayes_training_data,
                    language=l
                )

        # Sometimes an extraction can clean the query, eg "Tomorrow for two people" in "PEOPLE_NUMBER"
        # makes self.cleaned_q = "tomorrow", and self.cleaned_q is then reused in "DATETIME".
        self.cleaned_q = ""

        self.logger.debug("Extractor instantiated.")

    def extract_entities(self, q: str,
                         language: str,
                         country_alpha2: Optional[str] = None,
                         entity_types: Optional[Tuple] = None,
                         variables: Optional[dict] = None,
                         detect_language: bool = False,
                         day_start_minutes: Optional[int] = None,
                         day_start_hour: Optional[int] = None,
                         day_timerange: Optional[int] = None,
                         morning: Optional[Tuple] = None,
                         lunch: Optional[Tuple] = None,
                         afternoon: Optional[Tuple] = None,
                         evening: Optional[Tuple] = None,
                         night: Optional[Tuple] = None,
                         exact_time_timerange: Optional[int] = None,
                         am_pm: str = "",
                         timezone_str: Optional[str] = None,
                         produce_calendar_links: bool = False,
                         sector: Optional[str] = None,
                         ) -> dict:
        """

        :return:  {"score": "0"/"1", "DATE": ["2014-05-11", "2020-11-01"], "FIRST_NAME": ["John"], "DETECTED_LANGUAGE": ["it"], "text": "..."}
        """
        if len(q.replace(" ", "")) == 0:
            return {"score": "0", "text": "Empty query"}
        if variables is None or len(variables) == 0:
            return {"score": "0", "text": "No variables"}
        language = language[:2]

        today = arrow.now(variables.get("TIMEZONE_STR", "local"))
        self.humanized_today = f"{today.format('dddd', locale=language)} {today.day} {today.format('MMMM', locale=language)} {today.format('YYYY')}"  # humanize_arrow(date=arrow.now(variables.get("TIMEZONE_STR", "local")), language=language, round_to_minutes=0, absolute_datetime=True, field='date')

        self.humanized_now = f"{today.hour}:{today.minute:02d}"  # humanize_arrow(date=arrow.now(variables.get("TIMEZONE_STR", "local")), language=language, round_to_minutes=0, absolute_datetime=True, field='time')

        self.today_day_of_week = today.format('dddd', locale='it')

        self.tomorrow_day_of_week = (arrow.arrow.timedelta(minutes=60*24) + arrow.now(variables.get("TIMEZONE_STR", "local"))).format('dddd', locale='it')

        variables.update({"HUMANIZED_TODAY": self.humanized_today,
                          "HUMANIZED_NOW": self.humanized_now,
                          "HUMANIZED_DAY_OF_WEEK": self.today_day_of_week,
                          "HUMANIZED_TOMORROW_DAY_OF_WEEK": self.tomorrow_day_of_week,
                          "HUMANIZED_TODAY_NOW": self.dictionary.translation_dict("today_now_is", language=language) + self.humanized_today + ", " + self.humanized_now})

        result: Dict[str, str] = {"HUMANIZED_TODAY": self.humanized_today,
                                  "HUMANIZED_NOW": self.humanized_now,
                                  "HUMANIZED_DAY_OF_WEEK": self.today_day_of_week,
                                  "HUMANIZED_TOMORROW_DAY_OF_WEEK": self.tomorrow_day_of_week
                                  }
        any_success = False

        self.cleaned_q = q
        if detect_language:
            lan, conf = self.identifier.classify(q)
            if language != lan and conf > 0.95:
                language = lan
                result.update({"LANGUAGE": [language], "LANGUAGE_CHANGED": "true"})
            else:
                result.update({"LANGUAGE": [language], "LANGUAGE_CHANGED": "false"})
        else:
            language = language[:2]

        #self.logger.debug(f"extract_entities - entities requested: {entity_types}")
        if entity_types is None:
            entities_analyze = self.entities_accepted
        else:
            entities_analyze = self.entities_accepted.intersection(set(entity_types))

        self.logger.debug(f"extract_entities - entities to be analyzed: {entities_analyze}")
        if len(entities_analyze) == 0:
            return {"score": "0", "text": f"Dont know how to extract entity {entity_types}", "result": result}

        texts = []
        if "NONE" in entities_analyze:
            texts.append("Humanized variables produced. ")
            any_success = True
        if "OSCAR" in entities_analyze:
            extraction = self.extract_oscar(q=q,
                                            language=language,
                                            completions_model=self.completions_model,
                                            embedding_model=self.embedding_model,
                                            variables=variables
                                            )
            if extraction['score'] != "0":
                extraction.pop('score', "1")
                texts.append(extraction.pop("text", "OSCAR answered. "))
                any_success = True
                result.update(extraction)
            else:
                extraction.pop('score', "0")
                texts.append(extraction.pop("text", "OSCAR did not answer. "))

        if "FIRST_NAME" in entities_analyze:
            extraction = self.extract_first_name(q=q,
                                                 language=language,
                                                 use_indicator=False,
                                                 variables=variables)
            if extraction['score'] != "0":
                any_success = True
                extraction.pop('score', "1")
                texts.append(extraction.pop("text", "Name found."))
                result.update(extraction)
            else:
                extraction.pop('score', "0")
                texts.append(extraction.pop("text", "FIRST_NAME found nothing."))

        if "FIRST_NAME_LONG_TEXT" in entities_analyze:
            extraction = self.extract_first_name(q=q,
                                                 language=language,
                                                 use_indicator=True,
                                                 variables=variables)
            if extraction['score'] != "0":
                any_success = True
                extraction.pop('score', "1")
                texts.append(extraction.pop("text", "FIRST_NAME_LONG_TEXT: Name found in long text. "))
                result.update(extraction)
            else:
                extraction.pop('score', "0")
                texts.append(extraction.pop("text", "FIRST_NAME_LONG_TEXT found nothing. "))

        if "INTENT" in entities_analyze or "SMART_INTENT" in entities_analyze:
            if sector is not None:
                if self.allowed_intents_per_sector.get(sector) is None:
                    self.logger.warning(f"Sector {sector} not found, only private intent related to BUSINESS_ID allowed")
                    allowed_intents = set()
                else:
                    allowed_intents = set(self.allowed_intents_per_sector[sector])
            else:
                allowed_intents = set(self.allowed_sectors_per_intent.keys())
            embedding_extraction = self.embedding_intent_extraction(
                q=q,
                language=language,
                allowed_intents=allowed_intents,
                variables=variables
            )
            bayes_extraction = self.bayes_intent_extraction(
                q=q,
                language=language,
                allowed_intents=allowed_intents,
                variables=variables,
            )

            if embedding_extraction['score'] == "0" and bayes_extraction['score'] == '0':
                texts.append(f"{bayes_extraction['text']} {embedding_extraction['text']} ")
            else:
                all_results = []
                if bayes_extraction['score'] == '1':
                    all_results.extend(bayes_extraction['result_list'])
                if embedding_extraction['score'] == '1':
                    all_results.extend(embedding_extraction['result_list'])

                extraction = self.build_extract_intent_output(all_results=all_results,
                                                              variables=variables)

                any_success = True
                texts.append(f"{bayes_extraction['text']} {embedding_extraction['text']} ")
                result.update(extraction)

        if "PEOPLE_NUMBER" in entities_analyze:
            # look for "... *per* 3 persone" only if we expect something else with numbers
            look_for_indicator = "TIME" in entities_analyze or "DATETIME" in entities_analyze
            extraction = self.extract_people_number(q=q,
                                                    look_for_indicator=look_for_indicator,
                                                    language=language)
            if extraction['score'] != "0":
                any_success = True
                extraction.pop('score', "1")
                texts.append(extraction.pop("text", "Found number of people."))
                result.update(extraction)
            else:
                extraction.pop('score', "0")
                texts.append(extraction.pop("text", "PEOPLE_NUMBER found nothing."))

        if "PHONE_NUMBER" in entities_analyze:
            # Need always the country code
            if country_alpha2 is None:
                texts.append("WARNING: Phone number needs country_alpha2.")
            else:
                extraction = self.extract_phone_number(q=q,
                                                       country_alpha2=country_alpha2,
                                                       language=language,
                                                       variables=variables)
                if extraction['score'] != "0":
                    any_success = True
                    extraction.pop('score', "1")
                    texts.append(extraction.pop("text", f"Phone number found with {country_alpha2}."))
                    #result.update(extraction)
                else:
                    extraction.pop('score', "0")
                    texts.append(extraction.pop("text", "PHONE_NUMBER found nothing."))
                for k, v in extraction.items():
                    if k == "INTENT_ANSWER" and result.get("INTENT_ANSWER") is not None:
                        result["INTENT_ANSWER"] += v
                    elif k == "INTENT_INTEGRATION_MESSAGE" and result.get("INTENT_INTEGRATION_MESSAGE") is not None:
                        result["INTENT_INTEGRATION_MESSAGE"] += ", " + v
                    else:
                        result[k] = v
        #                    result.update(extraction)

        if "DATETIME" in entities_analyze:
            extraction = self.datetime_result(q=self.cleaned_q,
                                              timezone_str=timezone_str,
                                              language=language,
                                              extract_date=True,
                                              day_start_hour=day_start_hour,
                                              day_start_minutes=day_start_minutes,
                                              day_timerange=day_timerange,
                                              morning=morning,
                                              lunch=lunch,
                                              afternoon=afternoon,
                                              evening=evening,
                                              night=night,
                                              exact_time_timerange=exact_time_timerange,
                                              produce_calendar_links=produce_calendar_links,
                                              am_pm=am_pm
                                              )
            if extraction['score'] != "0":
                any_success = True
                extraction.pop('score', "1")
                texts.append(extraction.pop("text", "DATETIME ok."))
                result.update(extraction)
            else:
                extraction.pop('score', "0")
                texts.append(extraction.pop("text", "DATETIME found nothing."))
        if "TIME" in entities_analyze:
            extraction = self.datetime_result(q=self.cleaned_q,
                                              timezone_str=timezone_str,
                                              language=language,
                                              extract_date=False,
                                              day_start_hour=day_start_hour,
                                              day_start_minutes=day_start_minutes,
                                              day_timerange=day_timerange,
                                              morning=morning,
                                              lunch=lunch,
                                              afternoon=afternoon,
                                              evening=evening,
                                              night=night,
                                              exact_time_timerange=exact_time_timerange,
                                              am_pm=am_pm)
            if extraction['score'] != "0":
                any_success = True
                extraction.pop('score', "1")
                texts.append(extraction.pop("text", "Time OK."))
                result.update(extraction)
            else:
                extraction.pop('score', "0")
                texts.append(extraction.pop("text", "TIME found nothing."))

        if result.get("INTENT_ANSWER") is not None:
            if re.match(r'^[\s,.;\n]*$', result["INTENT_ANSWER"]):
                result["INTENT_ANSWER"]  = ''
                result["INTENT_ANSWER_BOOL"]  = "false"
            else:
                result["INTENT_ANSWER"] = re.sub(',+', ',', re.sub(', +,', ',', re.sub(', +,', ',', re.sub(', +,', ',', result["INTENT_ANSWER"]))))
        if any_success:
            score = "1"
        else:
            score = "0"
        return {"score": score, "result": result, "text": ' '.join(texts)}

    def extract_oscar(self, q: str,
                      language: str,
                      completions_model: str,
                      embedding_model: str,
                      variables: dict) -> Dict[str, Union[str,int]]:
        """
        Take 'q' and look for the most similar question in qa_df using questions_embedding.

        Then returns a prompt to be sent to a LLM completion endpoint.

        Variables used:

        OSCAR_CONTEXT: the context of the previous interaction. Mandatory if there were previous interactions
        OSCAR_CONVERSATION_ARRAY: a string representing a JSON: '[["Q1", "A1"], ["Q2", "A2"]]'. Mandatory if there were previous interactions
        BUSINESS_ID: mandatory
        FINAL_WELCOME_MESSAGE: mandatory
        SERVICE_NUMBER: mandatory

        OSCAR_FIRSTNAME:
        OSCAR_SURNAME:

        And returns the following variables:

        :return: {result: "0"/"1", NLP_QUESTIONS: "[]", NLP_OSCAR_CONTEXT: 'str', NLP_OSCAR_PROMPT: 'str', OSCAR_SURNAME: 'str'}
        """
        past_conversation = None
        if variables.get("BUSINESS_ID") is None:
            return {"score": "0", "text": "Oscar: BUSINESS_ID missing in variables. "}
        elif variables.get("FINAL_WELCOME_MESSAGE") is None and len(json.loads(variables.get("OSCAR_CONVERSATION_ARRAY", "[]"))) == 0:
            return {"score": "0", "text": "Oscar: FINAL_WELCOME_MESSAGE missing in variables and OSCAR_CONVERSATION_ARRAY empty. "}
        else:
            business_id = variables["BUSINESS_ID"]
            if self.oscar_questions_embeddings_dict.get(business_id) is None or self.oscar_qa_df_dict.get(business_id) is None:
                return {"score": "0", "text": f"Oscar: no embeddings or Q&A for ID {business_id}. "}
            self.logger.info(f"Conversation array: {variables.get('OSCAR_CONVERSATION_ARRAY', '[]')}")
            self.logger.info(f"OSCAR_CONTEXT: {variables.get('OSCAR_CONTEXT', '--Empty--')}")
            conversation_array = json.loads(variables.get("OSCAR_CONVERSATION_ARRAY", "[]"))
            if len(conversation_array) > 0:
                past_conversation = ""
                for qa in conversation_array:
                    if len(qa[0]) > 0:
                        past_conversation += f"\n Customer: {qa[0]}"
                    if len(qa[1]) > 0:
                        past_conversation += f"\n Representative: {qa[1]}"
            nlp_oscar_context = variables.get("OSCAR_CONTEXT", "")

        now = self.dictionary.translation_dict("if_useful_use", language=language) + self.dictionary.translation_dict("today_now_is", language=language) + self.humanized_today + ", " + self.humanized_now

        completion_context = produce_completion_context(question=q,
                                                        questions_embeddings=self.oscar_questions_embeddings_dict[business_id],
                                                        qa_df=self.oscar_qa_df_dict[business_id],
                                                        embedding_model=embedding_model,
                                                        embedding_threshold=self.embedding_threshold,
                                                        logger=self.logger)

        oscar_instructions = self.substitute_template_variables(self.oscar_instructions, variables)  # e.g. {{HUMANIZED_OPENING_HOURS}}
        # We haven't found any similar question. In this case if
        # we have a meaningful past conversation, let's just continue with the same context
        if completion_context is None:
            # Context has never been extracted
            if len(nlp_oscar_context) == 0:
                return {"score": "0", "text": "Oscar: No similar question found, and no previous context. "}
            # Context was previously extracted (nlp_oscar_context)
            else:
                context = nlp_oscar_context
                prompt = f"""{oscar_instructions}

 {context}

 {past_conversation}

 Produce a JSON structure with all variables."""
        else:
            completion_context = self.substitute_template_variables(completion_context, variables)  # e.g. {{HUMANIZED_OPENING_HOURS}}
            completion_context += ". " + now  # add today date and now time
            if past_conversation is not None:
                context = completion_context
                prompt = f"""{oscar_instructions}

 {context}

 {past_conversation}

 Produce a JSON structure with all variables."""
            else:
                context = completion_context
                prompt = f"""{oscar_instructions}

{context}

Representative: {variables.get("FINAL_WELCOME_MESSAGE")}
Customer: {q}

Produce a JSON structure with all variables."""
        max_tokens = int(4000 - len(prompt) / 3)
        if not self.oscar_use_openai_completion:
            return {"score": "1",
                    "OSCAR_MAX_TOKENS": str(max_tokens),
                    "OSCAR_CONTEXT": context,
                    "OSCAR_PROMPT": prompt,
                    "OSCAR_FIRST_NAME": variables.get("OSCAR_FIRST_NAME", ""),
                    "OSCAR_SURNAME": variables.get("OSCAR_SURNAME", "")
                    }
        else:
            # Ask OpenAI for an answer
            self.logger.info(f"PROMPT a OpenAI:   \n{prompt}")
            openai_result = oscar_answer_question(prompt=prompt,
                                            completions_model=completions_model,
                                            max_tokens=max_tokens)
            if openai_result["score"] == "0":
                result = {
                    "OSCAR_PRE_PROMPT": oscar_instructions,
                    "OSCAR_CONTEXT": context,
                    "OSCAR_PROMPT": prompt,
                    "OSCAR_CONVERSATION_ARRAY":  json.dumps(conversation_array)
                }
                result.update(openai_result)
                return result
            else:
                openai_result = oscar_answer_question(prompt=prompt,
                                                completions_model=completions_model)

                conversation_array.append([q, openai_result["OSCAR_ANSWER"]])

                result = {
                    "OSCAR_PRE_PROMPT": oscar_instructions,
                    "OSCAR_CONTEXT": context,
                    "OSCAR_PROMPT": prompt,
                    "OSCAR_CONVERSATION_ARRAY": json.dumps(conversation_array)
                }
                result.update(openai_result)
                return result

    def extract_people_number(self, q: str,
                              look_for_indicator: bool,
                              language: str) -> Dict[str, Union[str,int]]:
        """

        :param q:
        :param look_for_indicator: look for ".... *per* tre persone". True if it's used with other extractor "alle 7 per 3"
        :param language:
        :return:
        """
        self.logger.info(f"Called extract_people_number with query '{q}'")
        result = {"score": "0"}
        n_people = None
        self.logger.debug(f"PEOPLE: q prima: {q}")
        # for the replacement, better be sure there is only a single space as separator
        q = ' '.join(q.lower().split())
        for k, v in self.dictionary.people_string_replace(language).items():
            q = q.replace(k, v)
        self.logger.debug(f"q dopo: {q}")

        tokens = q.split()
        tokens, n_indexes, numbers = tokens2numbers(tokens, language)
        if len(numbers) == 0:
            return {"score": "0"}
        else:
            if not look_for_indicator:
                result["NUMBER_OF_PEOPLE"] = str(numbers[0])
                result["score"] = "1"
                return result
            else:
                def _extract_number(i_tokens: str, i_n_indexes, neighbors: dict):
                    """
                        "per 3 persone per le 7":

                        It takes 3 if neighbors is {"per": 1, "persone": -1}

                    """
                    score_dict = {}  # for the example in the docs will be {1: 2, 5: 1} because 3(index=1) has 2 neighbors
                    indexes_to_be_deleted = defaultdict(set)
                    for n in i_n_indexes:
                        for i, token in enumerate(i_tokens):
                            if neighbors.get(token) is not None:
                                if (neighbors[token] > 0) and (abs(n - i) <= neighbors[token]):
                                    #print(f">>>> {token}, {i}, {n}")
                                    score_dict[n] = score_dict.get(n, 0) + 1
                                    indexes_to_be_deleted[n].add(i)
                                elif (neighbors[token] < 0) and (abs(i -n) <= -neighbors[token]):
                                    #print(f"<<<< {token}, {i}, {n}")
                                    score_dict[n] = score_dict.get(n, 0) + 1
                                    indexes_to_be_deleted[n].add(i)

                    if len(score_dict) == 0:
                        return None, None
                    else:
                        winner_index = max(score_dict, key=score_dict.get)
                        winner = i_tokens[winner_index]
                        for index in indexes_to_be_deleted[winner_index]:
                            i_tokens[index] = ''
                        i_tokens[winner_index] = ''
                        return winner, i_tokens

                neighbors = self.dictionary.people_indicators(language=language)
                number_people, new_tokens = _extract_number(i_tokens=tokens, i_n_indexes=n_indexes, neighbors=neighbors)
                if number_people is not None:
                    self.cleaned_q = ' '.join(new_tokens)
                    return {"score": "1", "NUMBER_OF_PEOPLE": str(number_people)}
                else:
                    return {"score": "0"}

    def extract_phone_number(self, q: str,
                             country_alpha2: str,
                             language: str,
                             variables: dict
                             ) -> Dict[str, Union[str,int]]:
        result = {"score": "0"}
        if variables is None:
            variables = {}
        #numbers = [re.sub(r"\s+", "", x) for x in re.findall('[0-9\s]+', q) if len(x) > 8]
        numbers = [x.number for x in phonenumbers.PhoneNumberMatcher(q, country_alpha2.upper())]
        if len(numbers) == 0:
            result["score"] = "0"

            integration_message_string = self.training_data[language][self.training_data[language]["intent_name"] == "entity_phone_number_none"]["integration_message"].to_list()[0].get("first", "")

            result["INTENT_INTEGRATION_MESSAGE"] = self.substitute_template_variables(
                integration_message_string,
                variables
            )

            answer_string = self.training_data[language][self.training_data[language]["intent_name"] == "entity_phone_number_none"]["answer"].to_list()[0].get("first", "")

            result["INTENT_ANSWER"] = self.substitute_template_variables(
                answer_string,
                variables
            )

            self.logger.debug("extract_phone_number: No number found")
            return result
        else:
            extracted_phone_number_type = self.phone_types.get(phonenumbers.number_type(numbers[0]), "unknown")
            extracted_phone_number = phonenumbers.format_number(numbers[0], phonenumbers.PhoneNumberFormat.E164)
            result["EXTRACTED_PHONE_NUMBER"] = extracted_phone_number
            self.logger.debug(f"extract_phone_number: number {extracted_phone_number}, type {extracted_phone_number_type} found")

            result["score"] = "1"
            integration_message_string = self.training_data[language][self.training_data[language]["intent_name"] == "entity_phone_number"]["integration_message"].to_list()[0].get("first", "")

            result["INTENT_INTEGRATION_MESSAGE"] = self.substitute_template_variables(
                integration_message_string,
                variables
            )

            answer_string = self.training_data[language][self.training_data[language]["intent_name"] == "entity_phone_number"]["answer"].to_list()[0].get("first", "")

            result["INTENT_ANSWER"] = self.substitute_template_variables(
                answer_string,
                variables
            )

            return result

    def _preprocess_intent_ngrams(self, intent_sentences: dict,
                                  language: str) -> Tuple[Dict[str,Dict[str,float]], Dict[Tuple,str]]:
        """
        if not self.bayes_pattern_matching:

        * ngram_count = {ngram: count}  // how often each ngram appears
        * ngrams_cardinality_count = {n: total n-grams for each n}
        * ngram_intent_count = {ngram: {intent: count}}
        * intent_sentences = {intent: sentences for this intent}
        * total_sentences

        P (n | I) = count in this intent / sentences is I
                  = ngram_intent_count[ngram][intent] / len(intent_sentences[intent])
                  ( / ngrams_cardinality_count[n] era sbagliato)

        P (I) = intent_sentences[intent] / total_sentences

        P (n) = ngram_count[ngram] / total_sentences

        P(I | n) = P(n | I) * P(I) / P(n)
                 = ngram_intent_count[ngram][intent] / len(intent_sentences[intent]) *
                   intent_sentences[intent]  / total_sentences  *
                   total_sentences / ngram_count[ngram] =
                 = ngram_intent_count[ngram][intent] * intent_sentences[intent]  /
                   (len(intent_sentences[intent]) * ngram_count[ngram])

        Else:

        P(I | n) = 0.9 if one ngram matches, +0.1 for each match

        ==> Just record if the n-gram is there or not

        :param intent_sentences: {"callback": ["richiamatemi", "richiamami"....], ....}
        :param language:
        :return {'operatore': {'transfer_operator': 0.1, 'other_intent: 0.2, ...}, 'word': {...}},
                {('voglio', 'prenotare'): 'reservation', ...}
        """
        self.logger.debug(f"_preprocess_intent_ngrams called for {language}.")
        self.logger.debug(f"Found the following INTENTS: {intent_sentences.keys()}.")
        self.logger.debug(f"Found the following allowed sectors: {self.allowed_sectors_per_intent.keys()}")
        probability: Dict[str, Dict[str, float]] = {}
        ngram_tuple_intent: Dict[Tuple, str] = {}

        ngram_count = defaultdict(int)   # {ngram: count}
        ngrams_cardinality_count = defaultdict(int)     # {cardinality: total n-grams for each cardinality}
        ngram_intent_count: Dict[str, defaultdict] = {}  # {ngram: {intent: count}}
        total_sentences: int = 0
        all_ngrams = set()

        for intent in intent_sentences.keys():
            if intent not in self.allowed_sectors_per_intent.keys() and self.training_data[language][(self.training_data[language]["extraction_type"] == "__BAYES__") &
                                                                                                     (self.training_data[language]["intent_name"] == intent) &
                                                                                                     (self.training_data[language]["business_id"].notna())].empty:
                self.logger.error(f"Intent {intent} is not allowed, skipping.")
                continue
            for sentence in intent_sentences[intent]:
                # print(f"intent {intent}, sentence '{sentence}'")
                total_sentences += 1
                # if sentence.lower() == '%voglio parlare con mario':
                #     print(f"intent {intent}, sentence '{sentence}'")
                n_ngrams, cardinality_dict = self.extract_ngrams(q=sentence,
                                                                 language=language,
                                                                 training=True)
                if len(n_ngrams) == 0:
                    continue
                ### Identity ###
                # produce a dict with key=monograms tuple, value=intent,
                # so we can look for it when the q arrives
                ngram_tuple_intent[tuple('_'.join(n_ngrams[max(n_ngrams.keys())]).split('_'))] = intent

                for cardinality, ngrams in n_ngrams.items():
                    for ngram in ngrams:
                        if len(ngram) > 0:
                            all_ngrams.add(ngram)
                            ngram_count[ngram] += 1
                            ngrams_cardinality_count[cardinality] += 1
                            ngram_intent_count.setdefault(ngram, defaultdict(int))[intent] += 1

        for intent in intent_sentences.keys():
            if intent not in self.allowed_sectors_per_intent.keys() and self.training_data[language][(self.training_data[language]["extraction_type"] == "__BAYES__") &
                                                                                                     (self.training_data[language]["intent_name"] == intent) &
                                                                                                     (self.training_data[language]["business_id"].notna())].empty:
                self.logger.error(f"Training ngrams of not allowed intent: {intent}, skipping.")
                continue
            p_i = len(intent_sentences[intent]) / total_sentences
            self.logger.debug(f"P({intent}) with no text analysis in {language}: = {p_i}")
            for ngram in all_ngrams:
                if ngram_intent_count[ngram][intent] == 0 or ngram_count.get(ngram, 0) == 0:
                    continue
                # Don't count rare monograms unless they are sentences starting with %
                elif ngram_count[ngram] <= math.sqrt(len(intent_sentences)) and ngram.count("_") == 0 and ngram[0] != '%' and not self.bayes_pattern_matching:
                    # self.logger.debug(f"{ngram} has count {ngram_count.get(ngram)} => P = 0.")
                    continue
                # Don't count rare 2-grams
                elif ngram_count[ngram] <= 2 and ngram.count("_") == 1 and ngram[0] != '%' and not self.bayes_pattern_matching:
                    # self.logger.debug(f"{ngram} has count {ngram_count.get(ngram)} => P = 0.")
                    continue
                # Don't count n-grams appearing just once
                elif ngram_count[ngram] < 2 and ngram[0] != '%' and not self.bayes_pattern_matching:
                    # self.logger.debug(f"{ngram} has count {ngram_count.get(ngram)} => P = 0.")
                    continue
                else:
                    if ngram_intent_count[ngram][intent] > 0 and ngram[0] == '%':
                        probability.setdefault(ngram, {})[intent] = 1
                        continue
                    p_ngram_i = ngram_intent_count[ngram][intent] / len(intent_sentences[intent])
                    p_ngram = ngram_count[ngram] / total_sentences
                    computed_prob = p_ngram_i * p_i / p_ngram
                    if computed_prob > 0:
                        if computed_prob > 1:
                            if computed_prob > 1.000001:
                                self.logger.error(f"P>1: P({intent}|{ngram}) = {p_ngram_i}*{p_i}/{p_ngram}= {computed_prob}")
                            computed_prob = 1
                        probability.setdefault(ngram, {})[intent] = computed_prob
        # DEBUG if language == 'it':
        #    a = probability["%cercavo nnn"]
        # self.logger.debug("vvvv  probability for each ngram START")
        # self.logger.debug(probability)
        # self.logger.debug("^^^^  probability for each ngram END")

        return probability, ngram_tuple_intent

    @staticmethod
    def complementary_conjunction(l: list):
        """
        Union of distances

        :param l:
        :return: 1 - (1 - l[0]) * (1 - l[1]) * (1 - l[2]) ...
        """
        # distances = np.array([], dtype=np.float32)
        # Precision problems
        # for p in l:
        #     distances = np.append(distances, 1. - p)
        #     return 1. - distances.prod()
        l = [p for p in l if p > 0.0]
        if len(l) == 0:
            return 0.0
        elif len(l) == 1:
            return 1 - l[0]
        else:
            return Extractor.complementary_conjunction(l[1:]) * (1. - l[0])

    def compute_intent_probabilities(self, q, language, training: bool, allowed_intents, business_id: str = 'None') -> Dict[str, float]:
        """
        :return: {"intent_1": p1, "intent_2": p2...}
        """
        n_ngrams, cardinality_dict = self.extract_ngrams(q=q, language=language, training=training)

        self.logger.debug(f"compute_intent_probabilities: n_ngrams: {n_ngrams} for {language}.")
        # When we encounter a positive in the n-grams set this increases
        # the probability that the intent must be considered.
        # Specifically, as usual
        # P(I | n) = P (n | I) x P(I) / P(n)
        probabilities_dict: Dict[str, List[float]] = {}   # {intent: [P(intent | ngram1), P(intent | ngram2), ...]}

        for n, ngrams in n_ngrams.items():
            for ngram in ngrams:
                ngram_probability = self.probabilities_language_ngram_intent.get(language, {}).get(ngram)
                if ngram_probability is not None:
                    # print(f">>>> {ngram} searched in probabilities_language_ngram_intent")
                    for intent, p in self.probabilities_language_ngram_intent[language][ngram].items():
                        self.logger.debug(f"ngram: {ngram}, intent {intent}, p {p}")
                        if p > 0 and (intent in allowed_intents or intent in self.bayes_language_biz_intents_dict[language].get(business_id, [])):
                            probabilities_dict.setdefault(intent, []).append(p)
        probabilities = {}  # {intent: probability}

        # probabilities_dict = {"intent1": [p1, p2], "intent2": [p3, p4, p5]}
        # self.logger.debug(f"Probabilities list: {probabilities_dict}")
        for intent, pl in probabilities_dict.items():
            # self.logger.debug(f"Looking for identity for {tuple('_'.join(n_ngrams[max(n_ngrams.keys())]).split('_'))}")
            # if self.ngram_tuple_intent.get(language, {}).get(tuple('_'.join(n_ngrams[max(n_ngrams.keys())]).split('_'))) == intent:
            #     self.logger.debug(f"{tuple('_'.join(n_ngrams[max(n_ngrams.keys())]).split('_'))} has identity in {intent}, boosting by 0.9")
            #     pl.append(0.9)
            if 1 in pl:
                probabilities[intent] = 1.0
                break
            if not self.bayes_pattern_matching:
                probabilities[intent] = 1.0 - Extractor.complementary_conjunction(pl)
            else:
                probabilities[intent] = min(0.9 + len(pl) * 0.1, 1.0)
        return probabilities

    def extract_ngrams(self, q: str,
                       language: str,
                       training: bool) -> tuple[dict[[int, str], list[str]], dict[str, int]]:
        """
        Returns n_grams from 1 to max_ngrams.

        We need to have the cardinality of the n-gram in order
        to compute the probability that an n-gram appears:
                    p(ngram) = count(ngram) / count(all ngram with same cardinality)

        Sentences can have the biz sector as first word. In this case, if biz_sector,
        the sector is used as a monogram and not in n > 1-grams.

        Certain sentences can be input'd with underscore to indicate that uni-grams should
        not be considered, eg:

        "mi_chiamo ada"

        Keywords:
        "volevo domani appuntamento" produces con min_ngrams=2 ['volevo_domani', 'domani_appuntamento', 'volevo_appuntamento']
        "volevo domani *appuntamento"" produces con min_ngrams=2 ['volevo_domani', 'domani_appuntamento', 'appuntamento']

        Short sentences:
        training is True:
        "%pronto" =>  ['%pronto']
        "%buongiorno a lei" => ["%buongiorno a lei"]
        "call us back" => {1: ['call'], 2: ['call_us', 'call_back'], 3: ['%call_us_back', 'call_us_back']}
        training is False:
        "non sono pronto" produces [non_sono sono_pronto %non sono pronto]

        :param q: "conferma quando_era"
        :param language: language for excluding certain words
        :param training: is q a training sentence or a sentence to be analyzed
        :return:  {1: ['conferma'], 2: ['quando_era'], 3: ['conferma_quando_era', 'conferma_xxx_era']},
                  {'conferma': 1, 'quando_era': 2, 'conferma_quando_era': 3, 'conferma_xxx_era': 3}
        """
        language = language[:2].lower()
        ngrams = []
        n_ngrams = {}
        orig_tokens, n_indexes, numbers = self._clean_phrase(q=q, language=language)
        # tokens = [re.sub('[0-9]+', 'iii', t) for t in tokens]  # 123 123 => iii iii
        # tokens = [re.sub('[^ ]+@[^ ]+', '@@@', t) for t in tokens]  # mario@pippo => @@@
        # tokens = ['DDD' for t in tokens if t in self.dictionary.week_days(language) else t]
        tokens = []
        for t in orig_tokens:
            nt = re.sub('[0-9]+', 'iii', t)
            nt = re.sub('[^ ]+@[^ ]+', '@@@', nt)
            if nt in self.dictionary.week_days(language):
                nt = 'ddd'
            elif nt in self.dictionary.months(language):
                nt = 'mmm'
            elif nt in self.first_names_lang.get(language, []):
                nt = 'nnn'
            tokens.append(nt)
        tot_keywords = q.count('*')
        cardinality_dict = {}
        both_tokens = list(zip(orig_tokens, tokens))

        if training and q[0] == '%':
            # If a training sentence begins with %, take just the sentence
            # *without the substitution* otherwise "%I want to talk to mario" becomes
            # "%I want to talk to Nnn" and "%I want to talk to pippo" has a perfect match
            ngrams.append('_'.join(orig_tokens).strip())
        else:
            # Otherwise the original sentence and all ngrams
            s = '%' + '_'.join(tokens).strip()
            ngrams.append('%' + '_'.join(orig_tokens).strip())

            for i, (orig_t, t) in enumerate(both_tokens):
                #n_ngrams.setdefault(t.count('_') + 1, []).append(t)
                #cardinality_dict[t] = t.count('_') + 1
                ngrams.append(t)
                if t != orig_t:
                    ngrams.append(orig_t)
                for ng in range(2, self.max_ngrams + 1):
                    if i < len(both_tokens) - ng + 1:
                        seed = orig_t
                        seed2 = orig_t
                        for l in range(1, ng):
                            seed += "_" + both_tokens[i+l][0]
                            # create bigrams with i and i+2:
                            # if training only for *token, otherwise always
                            if ((seed2[0] == '*' and orig_t[0] == '*') or training is False) and i+l+1 < len(both_tokens):
                                seed2 += "_" + both_tokens[i+l+1][0]
                        ngrams.append(seed)

                        orig_seed = orig_t
                        orig_seed2 = orig_t
                        for l in range(1, ng):
                            orig_seed += "_" + both_tokens[i+l][1]
                            # create bigrams with i and i+2:
                            # if training only for *token, otherwise always
                            if ((orig_seed2[0] == '*' and t[0] == '*') or training is False) and i+l+1 < len(both_tokens):
                                orig_seed2 += "_" + both_tokens[i+l+1][1]
                        if orig_seed != seed:
                            ngrams.append(orig_seed)

        # produce 2-grams skipping the middle gram of a 3-gram. "pippo loves pluto" => pippo_pluto
        ngrams_copy = ngrams.copy()
        for ngram in ngrams_copy:
            # avoid that bigrams inputed as bigrams in the training sentence are split
            # eg "non_ricordo a che ora" should not produce "non_a"
            if ngram.count('_') == 2 and ngram[0] != '%' and ngram not in tokens and ngram not in orig_tokens and ngram[:len(ngram) - ngram[::-1].index('_')-1] not in tokens and ngram[:len(ngram) - ngram[::-1].index('_')-1] not in orig_tokens and ngram[ngram.index('_')+1:] not in tokens and ngram[ngram.index('_')+1:] not in orig_tokens:
                monos = ngram.split("_")
                ngrams.append(monos[0] + "_" + monos[2])

        for ngram in ngrams:
            cardinality = ngram.count('_') + 1
            if (cardinality >= self.min_ngrams and cardinality <= self.max_ngrams) or ngram[0] == '*' or ngram[0] == '%' or training is False:
                # If there is more than 1 keyword only record 2-grams with keywords, not monograms
                if ngram.count('*') >= tot_keywords:
                    ngram = ngram.replace('*', '')
                    n_ngrams.setdefault(cardinality, []).append(ngram)
                    cardinality_dict[ngram] = cardinality
        # print(f"{q} {n_ngrams}, {cardinality_dict}")
        return n_ngrams, cardinality_dict

    def bayes_intent_extraction(self, q: str,
                                language: str,
                                allowed_intents: Optional[set],
                                variables: Optional[dict]) -> Dict[str, Union[str,int]]:
        """

        :param q:
        :param language:
        :param allowed_intents:
        :param variables: State's variables from the decision table for substitution (eg HUMANIZED_OPENING_HOURS)
        :return:
        """

        if variables is None:
            self.logger.warning("No Variables (allowed in ")
            return {"score": "0", "text": "Missing variables field"}
        business_id = variables.get("BUSINESS_ID")
        if business_id is None:
            self.logger.error("No BUSINESS_ID found in variables")
            return {"score": "0", "text": "Missing BUSINESS_ID"}

        if allowed_intents is None:
            allowed_intents = set(self.allowed_sectors_per_intent.keys())
        self.logger.debug(f"Allowed intents: {allowed_intents}")
        probabilities = {}
        query_list = produce_windows(q=q, width=self.word_windows_width, step=self.word_windows_step)
        for query in query_list:
            probabilities.update(self.compute_intent_probabilities(q=query,
                                                                   language=language,
                                                                   training=False,
                                                                   allowed_intents=allowed_intents,
                                                                   business_id=business_id))

        self.logger.debug(f"Probabilities: {probabilities}, threshold: {self.probability_threshold}")

        intent_list = get_best_intent_from_bayes(df=self.training_data[language],
                                                 intent_probabilities=probabilities,
                                                 threshold=self.probability_threshold,
                                                 accepted_types=["__BAYES__"],
                                                 business_id=business_id,
                                                 allowed_intents=allowed_intents)

        # Produce result
        result_list = []
        if len(intent_list) == 0:
            return {"score": "0", "text": "Bayes found no intent. "}
        else:
            for e in intent_list:
                self.logger.debug(f"BAYES: intent: {e['intent_name']}, probability: {e['probability']}, query: {q}")
                #  {"answer_first": "....", "answer_second": "...", "integration_first": "....",
                #                "integration_second": "...", "intent_name": "..."}
                # {'sentence': 'confermo il mio arrivo', 'intent_type': '__EMBEDDINGS__', 'intent_id': '900730847256780', 'intent_name': 'appointment_confirmed', 'integration_message': {'first': "Voleva confermare l'appuntamento", 'second': ", inoltre voleva confermare l'appuntamento."}, 'answer': {'first': ', {{NLP_APPOINTMENT_CONFIRMED_MESSAGE=}}, ', 'second': ''}, 'row_hash': 'aea8700f11736dc2836917eb9c235a54', 'dot_product': 0.8672506335462569}

                answer_first = e.get('answer', {}).get('first', '')
                answer_second = e.get('answer', {}).get('second', '')

                if variables.get("BUSINESS_OPEN", "true") == "true":
                    action = e['intent_action_dict'].get(business_id, {}).get('open', {}).get('action', '')
                    action_input = (e['intent_action_dict']).get(business_id, {}).get('open', {}).get('action_input', list())
                    if len(action) > 0:
                        answer_first = e['intent_action_dict'].get(business_id, {}).get('open', {}).get('answer', {}).get('first')
                        answer_second = e['intent_action_dict'].get(business_id, {}).get('open', {}).get('answer', {}).get('second')
                else:
                    action = e['intent_action_dict'].get(business_id, {}).get('closed', {}).get('action', '')
                    action_input = e['intent_action_dict'].get(business_id, {}).get('closed', {}).get('action_input', list())
                    if len(action) > 0:
                        answer_first = e['intent_action_dict'].get(business_id, {}).get('open', {}).get('answer', {}).get('first')
                        answer_second = e['intent_action_dict'].get(business_id, {}).get('open', {}).get('answer', {}).get('second')

                intent_dict = {"answer_first": answer_first,
                               "answer_second": answer_second,
                               "integration_first": e.get('integration_message', {}).get('first', ''),
                               "integration_second": e.get('integration_message', {}).get('second', ''),
                               "intent_name": e['intent_name'],
                               "action": action,
                               "action_input": action_input
                               }

                result_list.append((e['probability'], intent_dict))
            return {"score": "1", "result_list": result_list, "text": "Bayes extraction worked. "}

    def embedding_intent_extraction(self, q: str,
                                    language: str,
                                    allowed_intents: Optional[set],
                                    variables: Optional[dict]) -> Dict[str, Union[str, int]]:
        """

        Returns:

        [(probability1, {"answer_first": "....", "answer_second": "...", "integration_first": "....",
               "integration_second": "...", "intent": "..."}),
         (probability2, {...})
         ...
        ]

        As it does bayes_intent_extraction

        :param q:
        :param language:
        :param allowed_intents:
        :param extract_name:
        :param variables: State's variables from the decision table for substitution (eg HUMANIZED_OPENING_HOURS)
        :return:
        """

        if variables is None:
            self.logger.error("No Variables??")
            return {"score": "0", "text": "Missing variables field"}
        business_id = variables.get("BUSINESS_ID")
        if business_id is None:
            self.logger.error("No BUSINESS_ID found in variables")
            return {"score": "0", "text": "Missing BUSINESS_ID"}

        if allowed_intents is None:
            allowed_intents = set(self.allowed_sectors_per_intent.keys())

        self.logger.debug(f"Allowed intents: {allowed_intents}")

        query_list = produce_windows(q=q, width=self.word_windows_width, step=self.word_windows_step)
        query_embeddings = openai.Embedding.create(input=query_list, model=self.embedding_model)["data"]
        query_embeddings = [np.array(e["embedding"]) for e in query_embeddings]
        if language not in self.training_data.keys():
            return {"score": "0", "text": f"Language '{language}' not found in training data."}
        # Get the intents, included the ones for this business ID
        intent_list = get_best_intent_from_embedding(df=self.training_data[language],
                                                     query_embeddings=query_embeddings,
                                                     threshold=self.embedding_threshold,
                                                     accepted_types=["__EMBEDDINGS__"],
                                                     business_id=business_id,
                                                     allowed_intents=allowed_intents)

        # Produce result
        result_list = []
        if len(intent_list) == 0:
            return {"score": "0", "text": "No intent found with embeddings"}
        else:
            for e in intent_list:
                self.logger.debug(f"intent: {e['intent_name']}, sentence: {e['sentence']}, distance: {e['dot_product']}, query: {q}")
                #  {"answer_first": "....", "answer_second": "...", "integration_first": "....",
                #                "integration_second": "...", "intent_name": "..."}
                # {'sentence': 'confermo il mio arrivo', 'intent_type': '__EMBEDDINGS__', 'intent_id': '900730847256780', 'intent_name': 'appointment_confirmed', 'integration_message': {'first': "Voleva confermare l'appuntamento", 'second': ", inoltre voleva confermare l'appuntamento."}, 'answer': {'first': ', {{NLP_APPOINTMENT_CONFIRMED_MESSAGE=}}, ', 'second': ''}, 'row_hash': 'aea8700f11736dc2836917eb9c235a54', 'dot_product': 0.8672506335462569}

                answer_first = e.get('answer', {}).get('first', '')
                answer_second = e.get('answer', {}).get('second', '')

                if variables.get("BUSINESS_OPEN", "true") == "true":
                    action = e['intent_action_dict'].get(business_id, {}).get('open', {}).get('action', '')
                    action_input = (e['intent_action_dict']).get(business_id, {}).get('open', {}).get('action_input', list())
                    if len(action) > 0:
                        answer_first = e['intent_action_dict'].get(business_id, {}).get('open', {}).get('answer', {}).get('first', '')
                        answer_second = e['intent_action_dict'].get(business_id, {}).get('open', {}).get('answer', {}).get('second', '')
                else:
                    action = e['intent_action_dict'].get(business_id, {}).get('closed', {}).get('action', '')
                    action_input = e['intent_action_dict'].get(business_id, {}).get('closed', {}).get('action_input', list())
                    if len(action) > 0:
                        answer_first = e['intent_action_dict'].get(business_id, {}).get('open', {}).get('answer', {}).get('first', '')
                        answer_second = e['intent_action_dict'].get(business_id, {}).get('open', {}).get('answer', {}).get('second', '')

                intent_dict = {"answer_first": answer_first,
                               "answer_second": answer_second,
                               "integration_first": e.get('integration_message', {}).get('first', ''),
                               "integration_second": e.get('integration_message', {}).get('second', ''),
                               "intent_name": e['intent_name'],
                               "action": action,
                               "action_input": action_input
                               }

                result_list.append((e['dot_product'], intent_dict))
        return {"score": "1", "result_list": result_list, "text": "Embedding extraction worked. "}

    def build_extract_intent_output(
            self,
            all_results,
            variables
    ) -> Dict[str, Union[str, int]]:
        """
        Called to glue together embedding and bayes extractions.

        order_result:    [
                (1.0, {'answer_first': ', {{NLP_URGENCY_MESSAGE=}},', 'answer_second': ', {{NLP_URGENCY_MESSAGE=}},', 'integration_first': 'Ha manifestato una certa urgenza nella sua richiesta', 'integration_second': ', inoltre ha manifestato una certa fretta', 'intent_name': 'urgency'}),
                (0.91, {'answer_first': "per i tamponi può prenotare l'appuntamento", 'answer_second': '', 'integration_first': 'voleva informazioni sui tamponi.', 'integration_second': '', 'intent_name': 'igea_tamponi_tampone'})]

        :param all_results: embedding + bayes results
        :param variables:
        :return:
        """
        result = {}
        ordered_results = [(e[0], e[1]) for e in sorted(all_results, key=lambda item: item[0], reverse=True)][:2]

        if len(ordered_results) == 2:
            # Urgency always second
            if ordered_results[0][1]["intent_name"] == "urgency":
                intent_dict_list = [ordered_results[1][1], ordered_results[0][1]]
            # If there are two intents get the second only if the score is very close
            elif ordered_results[1][0] > ordered_results[0][0] * 0.93:
                intent_dict_list = [ordered_results[0][1], ordered_results[1][1]]
            else:
                intent_dict_list = [ordered_results[0][1]]
        else:
            intent_dict_list = [ordered_results[0][1]]

        result["INTENT_INTEGRATION_MESSAGE"] = ""
        result["INTENT_ANSWER"] = ""
        result["INTENT_1"] = intent_dict_list[0]["intent_name"]
        result["ACTION"] = intent_dict_list[0]["action"]
        result["ACTION_INPUT"] = json.dumps(intent_dict_list[0]["action_input"])
        result["INTENT_INTEGRATION_MESSAGE"] += intent_dict_list[0]["integration_first"]
        result["INTENT_ANSWER"] += self.substitute_template_variables(
            intent_dict_list[0]["answer_first"],
            variables
        )
        result["INTENT_ANSWER_BOOL"] = "true"

        if len(intent_dict_list) > 1:
            result["INTENT_2"] = intent_dict_list[1]["intent_name"]
            # Better not to have appointment_forgotten and appointment_create together
            # or "request_information" and "request_openingtime" or "request_quotation"
            # If that's the case, no second integration
            if result["INTENT_1"].split("_")[0] != result["INTENT_2"].split("_")[0]:
                result["INTENT_INTEGRATION_MESSAGE"] += " " + intent_dict_list[1]["integration_second"]
                result["INTENT_ANSWER"] += " " + self.substitute_template_variables(
                    intent_dict_list[1]["answer_second"],
                    variables)
        return result

    def _clean_phrase(self, q: str, language: str):
        # self.logger.debug(f"query: {q}")
        q = q.lower()
        # for the replacement, better be sure there is only a single space as separator
        q = ' ' + ' '.join(q.replace('-', ' ').replace(';', ' ').replace(',', ' ').replace('.', ' ').replace("’", " ").replace("'", " ").split()).lower() + ' '
        for k, v in self.dictionary.phrasal_expression_replace(language).items():
            q = q.replace(k, v)
        tokens = [t for t in q.split() if t not in self.dictionary.excluded_words(language=language)]
        # self.logger.debug(f"Cleaned tokens: {tokens}")
        tokens, n_indexes, numbers = tokens2numbers(tokens, language)

        return tokens, n_indexes, numbers

    def extract_first_name(self, q: str, language: str,
                           use_indicator: bool = False,
                           variables: Optional[dict] = None) -> Dict[str, Union[str,int]]:
        """
        :param q:
        :param language:
        :param use_indicator: look for "sono ...", "mi chiamo..."
        :param variables: the vars
        :return:  {"FIRST_NAME": "John", "NAME_INDICATOR": "true", "score": "1"}
        """
        self.logger.info(f"Called extract_first_name with query '{q}', language: {language}, use_indicator: {use_indicator}")
        result = {"score": "0"}
        language = language[:2].lower()
        tokens, n_indexes, numbers = self._clean_phrase(q=q, language=language)
        token2indexes = {}
        for i, p in enumerate(tokens):
            token2indexes.setdefault(p, []).append(i)

        if not use_indicator:
            names = [w.capitalize() for w in tokens if w.lower() in self.first_names_lang[language]]
            if len(names) > 0:
                return {"FIRST_NAME": names[0].capitalize(), "score": "1"}
            else:
                return {"score": "0"}
        else:
            names = [w for w in tokens if w in self.first_names_lang[language]]
            if len(names) == 0:
                self.logger.debug(f"No name found")
                return {"score": "0"}
            self.logger.debug(f"Found these names (not filtered yet): {names}")
            first_name = None
            name_indicator = False
            for indicator, name_position in self.dictionary.first_name_indicators(language).items():
                if first_name is not None:
                    break
                if token2indexes.get(indicator) is not None:
                    # self.logger.debug(f"Found indicator: {indicator}")
                    name_indicator = True

                    for name in names:
                        if first_name is not None:
                            break
                        for indicator_index in token2indexes[indicator]:
                            if first_name is not None:
                                break
                            for name_index in token2indexes[name]:
                                if name_position > 0 and name_index > indicator_index:
                                    if name_index - indicator_index <= name_position:
                                        first_name = name
                                        break
                                    else:
                                        continue

                                elif name_position < 0 and name_index < indicator_index:
                                    if indicator_index - name_index >= name_position:
                                        first_name = name
                                        break
                                    else:
                                        continue
            # "Mario Rossi, chiamavo per la moto" => OK take name if at beginning
            if first_name is None:
                if token2indexes.get(names[0], [100])[0] == 0:
                    first_name = names[0]

        if first_name is None and name_indicator:
            return {"NAME_INDICATOR": "true", "score": "1"}
        elif first_name is not None and name_indicator:
            return {"FIRST_NAME": first_name.capitalize(), "NAME_INDICATOR": "true", "score": "1"}
        elif first_name is not None and not name_indicator:
            return {"FIRST_NAME": first_name.capitalize(), "NAME_INDICATOR": "false", "score": "1"}
        else:
            return result

    #TODO Delete?
    def add_name_info_to_result(self, result: Dict, q, language) -> Tuple[bool, Dict]:
        """
        :result: (name_understood, result with key-value "NAME_INDICATOR" and "FIRST_NAME" if...)
         """
        name_understood = False
        name_result = self.extract_first_name(q=q, language=language, use_indicator=True)
        if name_result is not None:
            if name_result.get("NAME_INDICATOR") is not None:
                result["NAME_INDICATOR"] = name_result["NAME_INDICATOR"]
            if name_result.get("FIRST_NAME") is not None:
                result["FIRST_NAME"] = name_result["FIRST_NAME"]
                name_understood = True
        return name_understood, result

    def _substitute_day_setters_dateparser(self, tokens: List,
                                           token2index: dict,
                                           language: str,
                                           timezone_str: str) -> (Optional[arrow.arrow.Arrow], int):
        """
        _extract_day("dopo domani", d=self.day_setters)

        :param q:
        :param d:
        :param language:

        """
        self.logger.debug(f"Called _substitute_day_setters_dateparser with language {language}")

        for s, value in self.dictionary.day_setters_substitute(language).items():
            if s in tokens:
                ag = Extractor.arrow_get(dateparser.parse(value,
                                                          languages=[language],
                                                          settings={'RETURN_AS_TIMEZONE_AWARE': True})
                                         )
                if ag is not None:
                    self.logger.debug(f"Temporal adverb {s} at position {token2index[s]}")
                    return ag.to(timezone_str), token2index[s]
        return None, -1

    @staticmethod
    def arrow_get(date, timezone_str: Optional[str] = None) -> Optional[arrow.arrow.Arrow]:
        """
        Just a wrap to arrow.get() with timezone. Date can be string, Datetime, tuple etc.
        :return:
        """
        if date is None:
            return None
        else:
            if timezone_str is None:
                return arrow.get(date)
            else:
                return arrow.get(date).to(timezone_str)

    def _extract_time_setters(self, tokens: List, d: dict) -> Optional[Tuple]:
        """
        _extract_time_setters("dopo domani", d=Dictionary.time_setters('it'))

        """
        # self.logger.debug(f"_extract_time_range: d={d}")
        for s, v in d.items():
            if s in tokens:
                return v()
        return -1, -1, -1

    def extract_datetime(self, q: str,
                         timezone_str: str,
                         language: str,
                         extract_date: bool = True,
                         day_start_minutes: Optional[int] = None,
                         day_start_hour: Optional[int] = None,
                         day_timerange: Optional[int] = None,
                         morning: Optional[Tuple] = None,
                         lunch: Optional[Tuple] = None,
                         afternoon: Optional[Tuple] = None,
                         evening: Optional[Tuple] = None,
                         night: Optional[Tuple] = None,
                         exact_time_timerange: Optional[int] = None,
                         am_pm: str = ""
                         ) -> Tuple:
        """
        Extract a date, a time and assign a range of validity in minutes.

        E.g. (running the 19th of, May 2020)

        "oggi"                                  ->  2020-05-29 08:00, 16 hours
        "domani pomeriggio"                     ->  2020-05-20 15:00, 4 hours
        "dopodomani sera alle 7 e un quarto     ->  2020-05-21 19:15, 30 minutes

        """
        self.logger.info(f"Called extract_datetime with query '{q}'")
        start_function = arrow.now()
        day = (day_start_hour, day_start_minutes, day_timerange)

        extracted_day: Optional[arrow.arrow.Arrow] = None
        extracted_time: Optional[arrow.arrow.Arrow] = None
        time_range: Optional[float] = None

        self.logger.debug(f"q prima: {q}")
        # for the replacement, better be sure there is only a single space as separator
        q = ' '.join(q.replace('-', ' ').replace(';', ' ').replace(',', ' ').replace(':', ' ').split()).lower()
        for k, v in self.dictionary.time_string_replace(language).items():
            q = q.replace(k, v)
        self.logger.debug(f"q dopo: {q}")

        tokens = q.split()
        # We could have {'t': [i1, i2], ...} because words could be repeated,
        # but we are dealing with short sentences
        token2index = dict((p, i) for i, p in enumerate(tokens))
        tokens, n_indexes, numbers = tokens2numbers(tokens, language)
        self.logger.debug(f"Tokens, index of numbers, numbers after tokens2numbers: {tokens}, {n_indexes}, {numbers}")
        # Disambiguation btw am and pm can happen before indication of the time,
        # e.g.  "tomorrow morning at 5"
        if am_pm == "":
            for s in self.dictionary.am_pm(language).keys():
                if s in tokens:
                    self.logger.debug(f"Trovato am/pm setter {s}")
                    am_pm = self.dictionary.am_pm(language)[s]
                    tokens = [t for t in tokens if t != s]
                    tokens, n_indexes, numbers = tokens2numbers(tokens, language)
                    token2index = dict((p, i) for i, p in enumerate(tokens))
                    self.logger.debug(f"Settato am/pm a {am_pm}, new tokens: {tokens}")
                    break
        # Look for other indications ("alle 4", "pomeriggio"...)
        # There are numbers and there is a time separator ("alle", "at")
        time_separators = list(set(tokens).intersection(self.dictionary.day_time_separator(language)))

        def _get_indicators_position(indicator, tokens, token2index, language):
            indicator_position = -1
            for ind in list(indicator(language)):
                if ind in tokens:
                    indicator_position = token2index[ind]
                    self.logger.debug(f"Found indicator {ind} at position {indicator_position}")
                    break
            return indicator_position

        # is there day or days?
        day_indicator_position = _get_indicators_position(indicator=self.dictionary.day_indicator,
                                                          tokens=tokens,
                                                          token2index=token2index,
                                                          language=language
                                                          )
        # is there hour / hours / minutes etc?
        time_indicator_position = _get_indicators_position(indicator=self.dictionary.time_indicator,
                                                           tokens=tokens,
                                                           token2index=token2index,
                                                           language=language
                                                           )
        # tra, in
        future_indicator_position = _get_indicators_position(indicator=self.dictionary.future_indicator,
                                                             tokens=tokens,
                                                             token2index=token2index,
                                                             language=language
                                                             )

        # fa, ago
        past_indicator_position = _get_indicators_position(indicator=self.dictionary.past_indicator,
                                                           tokens=tokens,
                                                           token2index=token2index,
                                                           language=language
                                                           )

        # scorso, past
        past_adverb_position = _get_indicators_position(indicator=self.dictionary.past_adverb_indicator,
                                                        tokens=tokens,
                                                        token2index=token2index,
                                                        language=language
                                                        )
        # questo, this
        this_week_adverb_position = _get_indicators_position(indicator=self.dictionary.this_week_indicator,
                                                             tokens=tokens,
                                                             token2index=token2index,
                                                             language=language
                                                             )
        # prossimo, next
        next_week_adverb_position = _get_indicators_position(indicator=self.dictionary.next_week_indicator,
                                                             tokens=tokens,
                                                             token2index=token2index,
                                                             language=language
                                                             )

        # self.logger.debug(f">>>>>>>>>  Timing 10 {(arrow.now() - start_function).microseconds}")
        # start_function = arrow.now()
        # Might be "in two hours", which parse understands. "In two days" is dealt later

        if len(numbers) > 0 and time_indicator_position > -1 and (future_indicator_position > -1 or past_indicator_position > -1):
            q_relative_time = ' '.join([t for i, t in enumerate(tokens) if i <= max(time_indicator_position, future_indicator_position, past_indicator_position)])
            self.logger.debug(f"Found relative time query: {q_relative_time}")

            extracted_day = Extractor.arrow_get(dateparser.parse(q_relative_time,
                                                                 languages=[language],
                                                                 settings={'RETURN_AS_TIMEZONE_AWARE': True}),
                                                timezone_str)
            extracted_time = extracted_day
            time_range = exact_time_timerange

        fix_past_future = False  # Try to fix when extracted dates are in the past but should be the future (e.g. "1 january")

        month_found: Optional[str] = None
        weekday_position: int = -1
        day_setter_adverb_position: int = -1
        month_position: int = -1
        time_separator_position: int = -1
        # When start looking for time information? If we know nothing, we start from
        # beginning. Then if we find dates etc we put this int forward

        # Let's see if there are "altroieri", "ieri" etc.
        # If so just set the day.
        if extract_date and extracted_day is None:
            extracted_day, day_setter_adverb_position = self._substitute_day_setters_dateparser(tokens=tokens, token2index=token2index, language=language, timezone_str=timezone_str)
            #?? past_adverb_position.append(day_setter_adverb_position)
            self.logger.debug(f"extracted_day from _substitute_day_setters_dateparser: {extracted_day}")
            fix_past_future = False

        # try with number + month (and if there was any weekday is not considered)
        # We have excluded "next monday" and "last monday"
        # Let's see if there is number + month, without considering weekday (ppl often say 'monday 27 february' even when the 27 feb is not monday)
        if extract_date and not extracted_day:
            self.logger.debug("Trying with number + month")
            for month in self.dictionary.months(language):
                month_position_temp = token2index.get(month)
                if month_position_temp is not None:
                    month_position = month_position_temp
                    month_found = month  # useless for now
                    #TODO lasciarlo qui o su?
                    if extracted_day is None:
                        if len(n_indexes) > 0:
                            if abs(n_indexes[0] - month_position) <= 2:
                                parsed_date = dateparser.parse(str(tokens[n_indexes[0]]) + " " + month,
                                                               languages=[language],
                                                               settings={'RETURN_AS_TIMEZONE_AWARE': True}),
                                if parsed_date[0] is not None:
                                    extracted_day = Extractor.arrow_get(parsed_date[0], timezone_str)
                                    fix_past_future = True
                                    self.logger.debug(f"EXTRACTED DAY: Found through number and month {extracted_day}")
        # self.logger.debug(f">>>>>>>>>  Timing 20 {(arrow.now() - start_function).microseconds}")
        # start_function = arrow.now()
        # look for weekday
        # "martedi prossimo / passato" or "next tuesday" are not understood by parse,
        # They are always in the past
        # day might be extracted by other methods, but we still need the position of weekday
        if extract_date and extracted_day is None:
            for wd in self.dictionary.week_days(language):
                weekday_position_temp = token2index.get(wd)
                if weekday_position_temp is not None:
                    weekday_position = weekday_position_temp
                    weekday_found = wd
                    self.logger.debug(f"Found week day ({weekday_found}).")
                    if extracted_day is None:
                        extracted_day = Extractor.arrow_get(dateparser.parse(wd,
                                                                             languages=[language],
                                                                             settings={'RETURN_AS_TIMEZONE_AWARE': True}),
                                                            timezone_str)
                        fix_past_future = True
                        if extracted_day is not None:
                            self.logger.debug(f"EXTRACTED DAY: Found through day of the week {extracted_day}")

        # parse does understand "in 1 day" but not "in 1 day at 5"
        if day_indicator_position > -1 and extract_date:
            if len(time_separators) > 0:
                q_just_date = ' '.join([t for i, t in enumerate(tokens) if i < token2index[time_separators[0]]])
            else:
                q_just_date = ' '.join(tokens)
            self.logger.debug(f"q_just_date: {q_just_date}")
            extracted_day = Extractor.arrow_get(dateparser.parse(q_just_date,
                                                                 languages=[language],
                                                                 settings={'RETURN_AS_TIMEZONE_AWARE': True}),
                                                timezone_str)
            if extracted_day is not None:
                fix_past_future = True

        # self.logger.debug(f">>>>>>>>>  Timing 30 {(arrow.now() - start_function).microseconds}")
        # start_function = arrow.now()
        self.logger.debug(f"weekday_position: {weekday_position}, past_adverb_position: {past_adverb_position}, "
                          f"this_week_adverb_position: {this_week_adverb_position}, next_week_adverb_position: {next_week_adverb_position},"
                          f"month_position: {month_position}")

        if extracted_day is not None and fix_past_future:
            # check the past
            if past_adverb_position > -1:
                self.logger.debug(
                    f"Found past temporal adverb ({tokens[past_adverb_position]}) and day ({extracted_day}).")
                while extracted_day >= arrow.utcnow():
                    extracted_day = extracted_day.shift(weeks=-1)
            # check future (this week)
            elif this_week_adverb_position > -1:
                self.logger.debug(
                    f"Found future this week temporal adverb ({tokens[this_week_adverb_position]}) and day ({extracted_day}).")
                while extracted_day <= arrow.utcnow():
                    if month_found:
                        extracted_day = extracted_day.shift(years=1)
                    else:
                        extracted_day = extracted_day.shift(weeks=1)
            # check future (next week)
            elif next_week_adverb_position > -1:
                self.logger.debug(
                    f"Found future next week temporal adverb ({tokens[next_week_adverb_position]}) and day ({extracted_day}).")
                while extracted_day.shift(weeks=-1) <= arrow.utcnow():
                    if month_found:
                        extracted_day = extracted_day.shift(years=1)
                    else:
                        extracted_day = extracted_day.shift(weeks=1)
            # If there is nothing, always take the closest in the future
            else:
                self.logger.debug(
                    f"No temporal adverb, but day ({extracted_day}), bring eventually to the future.")
                while extracted_day < arrow.now(extracted_day.tzinfo).floor('day'):
                    if month_found:
                        extracted_day = extracted_day.shift(years=1)
                    else:
                        extracted_day = extracted_day.shift(weeks=1)

        # self.logger.debug(f">>>>>>>>>  Timing 40 {(arrow.now() - start_function).microseconds}")
        # start_function = arrow.now()
        if extract_date:
            self.logger.debug(f"extracted_day: {extracted_day}, time_indicator_position: {time_indicator_position}, time_separators: {time_separators}")

            self.logger.debug(f"Time separators: {time_separators}")
            self.logger.debug(f"n_indexes: {n_indexes}, time_separators: {time_separators}, extract_date: {extract_date}")

            # Now we need to separate the "date" part from the "time" part
            max_date_term_position = max(weekday_position, this_week_adverb_position, past_adverb_position,
                                         month_position, next_week_adverb_position, day_setter_adverb_position,
                                         day_indicator_position)
            self.logger.debug(f"max_date_term_position: {max_date_term_position}")
        else:
            max_date_term_position = 0
        # self.logger.debug(f">>>>>>>>>  Timing 41 {(arrow.now() - start_function).microseconds}")
        # start_function = arrow.now()

        # let's look for the first "alle"/"at" etc after date terms
        if len(time_separators) > 0:
            for ts in time_separators:
                if token2index[ts] < max_date_term_position:
                    continue
                else:
                    time_separator_position = token2index[ts]
                    break

        if time_separator_position >= 0:
            time_start_position = time_separator_position + 1
        else:
            if extract_date is True:
                time_start_position = max_date_term_position + 1
            else:
                time_start_position = 0
        # self.logger.debug(f">>>>>>>>>  Timing 42 {(arrow.now() - start_function).microseconds}")
        # start_function = arrow.now()

        self.logger.debug(f"\n\nTime analysis starts at index: {time_start_position} of {tokens} ({time_separator_position})")
        time_query = ' '.join(tokens[time_start_position:])
        self.logger.debug(f"TIME QUERY: {time_query}")
        if time_start_position >= len(tokens) and extracted_time is None:
            self.logger.debug("Nothing left for time analysis.")
        else:
            if extracted_time is None:
                extracted_time, time_range = self.extract_hours_minutes(q=time_query,
                                                                        am_pm=am_pm,
                                                                        day=day,
                                                                        morning=morning,
                                                                        lunch=lunch,
                                                                        afternoon=afternoon,
                                                                        evening=evening,
                                                                        night=night,
                                                                        exact_time_timerange= exact_time_timerange,
                                                                        timezone_str=timezone_str,
                                                                        language=language,
                                                                        extracted_day=extracted_day
                                                                        )
                self.logger.debug(f"extracted_day: {extracted_day}, extracted_time: {extracted_time}, time_range: {time_range}")

        # extracted day = 1
        #       extracted_time = 0 (for now should not happen) return day but fewer humanized
        #       extracted_time = 1 fine
        # extracted day = 0
        #       extracted_time = 0 return 0
        #       extracted_time = 1 return just the time
        #
        # self.logger.debug(f">>>>>>>>>  Timing 50 {(arrow.now() - start_function).microseconds}")
        return extracted_day, extracted_time, time_range

    def datetime_result(self,
                        q: str,
                        timezone_str: str,
                        language: str,
                        extract_date: bool = True,
                        day_start_minutes: Optional[int] = None,
                        day_start_hour: Optional[int] = None,
                        day_timerange: Optional[int] = None,
                        morning: Optional[Tuple] = None,
                        lunch: Optional[Tuple] = None,
                        afternoon: Optional[Tuple] = None,
                        evening: Optional[Tuple] = None,
                        night: Optional[Tuple] = None,
                        exact_time_timerange: Optional[int] = None,
                        am_pm: str = "",
                        produce_calendar_links: bool = False
                        ) -> Dict[str, Union[str,int]]:
        """


                                    extract_date,
                                    extracted_day,
                                    extracted_time,
                                    day,
                                    time_range,
                                    timezone_str,
                                    language

        """
        if day_start_hour is None:
            day_start_hour = self.day[0]
        if day_start_minutes is None:
            day_start_minutes = self.day[1]
        if day_timerange is None:
            day_timerange = self.day[2]
        if morning is None:
            morning = self.morning
        if lunch is None:
            lunch = self.lunch
        if afternoon is None:
            afternoon = self.afternoon
        if evening is None:
            evening = self.evening
        if night is None:
            night = self.night
        if exact_time_timerange is None:
            exact_time_timerange = self.exact_time_timerange  # "Alle 5 e mezza" => (17, 30, 30)
        if am_pm is None:
            am_pm = self.am_pm

        result = {"score": "0"}

        extracted_day, extracted_time, time_range = self.extract_datetime(
            q=q,
            timezone_str=timezone_str,
            language=language,
            extract_date=extract_date,
            day_start_minutes=day_start_minutes,
            day_start_hour=day_start_hour,
            day_timerange=day_timerange,
            morning=morning,
            lunch=lunch,
            afternoon=afternoon,
            evening=evening,
            night=night,
            exact_time_timerange=exact_time_timerange,
            am_pm=am_pm,
        )

        day = (day_start_hour, day_start_minutes, day_timerange)

        result_final_datetime_utc = None
        result_final_datetime = None  # final_datetime.replace(microsecond=0).isoformat(),
        result_just_date = None  # final_datetime.format("YYYY-MM-DD"),
        result_just_time = None
        result_to_time = None
        result_time_range_minutes = None
        result_humanized_datetime = None
        result_humanized_just_time = None
        result_humanized_just_date = None
        result_google_calendar_link = None
        result_outlook_calendar_link = None
        result_ms365_calendar_link = None

        if extracted_day is not None:
            if extracted_time is not None:
                final_datetime = extracted_day.replace(hour=extracted_time.hour,
                                                       minute=extracted_time.minute).to(timezone_str)
                result_final_datetime = final_datetime.replace(microsecond=0).isoformat()

                result_just_date = final_datetime.format("YYYY-MM-DD")
                result_humanized_datetime = humanize_arrow(date=final_datetime.to(timezone_str),
                                                           language=language,
                                                           round_to_minutes=self.round_to_minutes)

                result_humanized_just_date = humanize_arrow(date=final_datetime.to(timezone_str),
                                                            language=language,
                                                            round_to_minutes=self.round_to_minutes,
                                                            field='date')

                extracted_time_arrow = Extractor.arrow_get(extracted_time, timezone_str)
                extracted_datetime_arrow = Extractor.arrow_get(final_datetime, timezone_str)
                result_just_time = extracted_time_arrow.format("HH:mm")
                result_humanized_just_time = humanize_arrow(date=extracted_time_arrow,
                                                            language=language,
                                                            round_to_minutes=self.round_to_minutes,
                                                            field='time')
                result_time_range_minutes = str(time_range)
                result_to_time = extracted_time_arrow.shift(minutes=time_range).replace(microsecond=0).format("HH:mm")
                result_final_datetime_utc = extracted_datetime_arrow.to('utc').format('YYYY-MM-DDTHH:mm:ss.000') + 'Z'
                # Add: &details=DESCRIPTION&location=LOCATION&text=TITLE
                if produce_calendar_links:
                    result_google_calendar_link = f"https://calendar.google.com/calendar/render?action=TEMPLATE&dates={extracted_datetime_arrow.to('utc').format('YYYYMMDDTHHmm')}00Z%2F{extracted_datetime_arrow.to('utc').format('YYYYMMDDTHHmm')}00Z&text=BUSY&details="
                    microsoft_params = f"enddt={extracted_datetime_arrow.shift(minutes=time_range).to('utc').format('YYYY-MM-DD')}T{extracted_datetime_arrow.shift(minutes=time_range).to('utc').format('HH')}%3A{extracted_datetime_arrow.shift(minutes=time_range).to('utc').format('mm')}%3A00%2B00%3A00&path=%2Fcalendar%2Faction%2Fcompose&rru=addevent&startdt={extracted_datetime_arrow.to('utc').format('YYYY-MM-DD')}T{extracted_datetime_arrow.to('utc').format('HH')}%3A{extracted_datetime_arrow.to('utc').format('mm')}%3A00%2B00%3A00"
                    # Add: &body=DESCRIPTION&location=LOCATION&subject=TITLE
                    result_outlook_calendar_link = f"https://outlook.office.com/calendar/0/deeplink/compose?{microsoft_params}"
                    result_ms365_calendar_link = f"https://outlook.office.com/calendar/0/deeplink/compose?{microsoft_params}"
            # site:
            # https://outlook.office.com/calendar/0/deeplink/compose?enddt=2021-06-04T21%3A45%3A00%2B00%3A00&path=%2Fcalendar%2Faction%2Fcompose&rru=addevent&startdt=2021-06-04T21%3A30%3A00%2B00%3A00
            #   https://outlook.live.com/calendar/0/deeplink/compose?enddt=2021-06-03T18%3A45%3A00%2B00%3A00&path=%2Fcalendar%2Faction%2Fcompose&rru=addevent&startdt=2021-06-03T18%3A15%3A00%2B00%3A00
            # https://outlook.office.com/calendar/0/deeplink/compose?enddt=2021-06-04T21%3A45%3A00%2B00%3A00&path=%2Fcalendar%2Faction%2Fcompose&rru=addevent&startdt=2021-06-04T21%3A30%3A00%2B00%3A00
            else:
                result_just_date = extracted_day.format("YYYY-MM-DD")
                result_humanized_just_date = humanize_arrow(date=extracted_day.to(timezone_str),
                                                            language=language,
                                                            round_to_minutes=self.round_to_minutes,
                                                            field='date')
                result_time_range_minutes = str(day[2])
        else:  # extracted_day is None
            if extracted_time is not None:
                if not extract_date:
                    extracted_time_arrow = Extractor.arrow_get(extracted_time, timezone_str)
                    result_just_time = extracted_time_arrow.format("HH:mm")
                    result_humanized_just_time = humanize_arrow(date=extracted_time_arrow,
                                                                language=language,
                                                                round_to_minutes=self.round_to_minutes,
                                                                field='time')
                    result_time_range_minutes = str(time_range)
                    result_to_time = extracted_time_arrow.shift(minutes=time_range).replace(microsecond=0).format("HH:mm")
                else:
                    final_datetime = extracted_time.to(timezone_str)
                    result_final_datetime = final_datetime.replace(microsecond=0).isoformat()

                    result_just_date = final_datetime.format("YYYY-MM-DD")
                    result_humanized_datetime = humanize_arrow(date=final_datetime.to(timezone_str),
                                                               language=language,
                                                               round_to_minutes=self.round_to_minutes)

                    result_humanized_just_date = humanize_arrow(date=final_datetime.to(timezone_str),
                                                                language=language,
                                                                round_to_minutes=self.round_to_minutes,
                                                                field='date')

                    extracted_time_arrow = Extractor.arrow_get(extracted_time, timezone_str)
                    extracted_datetime_arrow = Extractor.arrow_get(final_datetime, timezone_str)
                    result_final_datetime_utc = extracted_datetime_arrow.to('utc').format('YYYY-MM-DDTHH:mm:ss.000') + 'Z'
                    result_just_time = extracted_time_arrow.format("HH:mm")
                    result_humanized_just_time = humanize_arrow(date=extracted_time_arrow,
                                                                language=language,
                                                                round_to_minutes=self.round_to_minutes,
                                                                field='time')
                    result_time_range_minutes = str(time_range)
                    result_to_time = extracted_time_arrow.shift(minutes=time_range).replace(microsecond=0).format("HH:mm")
                    # Add: &details=DESCRIPTION&location=LOCATION&text=TITLE
                    if produce_calendar_links:
                        result_google_calendar_link = f"https://calendar.google.com/calendar/render?action=TEMPLATE&dates={extracted_datetime_arrow.to('utc').format('YYYYMMDDTHHmm')}00Z%2F{extracted_datetime_arrow.to('utc').format('YYYYMMDDTHHmm')}00Z&text=BUSY&details="
                        microsoft_params = f"enddt={extracted_datetime_arrow.shift(minutes=time_range).to('utc').format('YYYY-MM-DD')}T{extracted_datetime_arrow.shift (minutes=time_range).to('utc').format('HH')}%3A{extracted_datetime_arrow.shift (minutes=time_range).to('utc').format('mm')}%3A00%2B00%3A00&path=%2Fcalendar%2Faction%2Fcompose&rru=addevent&startdt={extracted_datetime_arrow.to ('utc').format('YYYY-MM-DD')}T{extracted_datetime_arrow.to ('utc').format('HH')}%3A{extracted_datetime_arrow.to ('utc').format('mm')}%3A00%2B00%3A00"
                        # Add: &body=DESCRIPTION&location=LOCATION&subject=TITLE
                        result_outlook_calendar_link = f"https://outlook.office.com/calendar/0/deeplink/compose?{microsoft_params}"
                        result_ms365_calendar_link = f"https://outlook.office.com/calendar/0/deeplink/compose?{microsoft_params}"
            else:
                return {"score": "0"}

        if result_final_datetime is not None:
            result.update({"DATETIME": result_final_datetime})
            result["score"] = "1"
        if result_final_datetime_utc is not None:
            result.update({"DATETIME_UTC": result_final_datetime_utc})
            result["score"] = "1"
        if result_just_date is not None:
            result.update({"JUST_DATE": result_just_date})
            result["score"] = "1"
        if result_just_time is not None:
            result.update({"JUST_TIME": result_just_time})
            result["score"] = "1"
        if result_to_time is not None:
            result.update({"TO_TIME": result_to_time})
            result["score"] = "1"
        if result_time_range_minutes is not None:
            result.update({"TIME_RANGE_MINUTES": result_time_range_minutes})
            result["score"] = "1"
        if result_humanized_datetime is not None:
            result.update({"HUMANIZED_DATETIME": result_humanized_datetime})
            result["score"] = "1"
        if result_humanized_just_time is not None:
            result.update({"HUMANIZED_JUST_TIME": result_humanized_just_time})
            result["score"] = "1"
        if result_humanized_just_date is not None:
            result.update({"HUMANIZED_JUST_DATE": result_humanized_just_date})
            result["score"] = "1"
        if result_google_calendar_link is not None:
            result.update({"GOOGLE_CALENDAR_LINK": result_google_calendar_link})
            result["score"] = "1"
        if result_ms365_calendar_link is not None:
            result.update({"MS365_CALENDAR_LINK": result_ms365_calendar_link})
            result["score"] = "1"
        if result_outlook_calendar_link is not None:
            result.update({"OUTLOOK_CALENDAR_LINK": result_outlook_calendar_link})
            result["score"] = "1"

        return result

    def extract_hours_minutes(self,
                              q: str,
                              am_pm: str,
                              day: Optional[Tuple],
                              morning: Optional[Tuple],
                              lunch: Optional[Tuple],
                              afternoon: Optional[Tuple],
                              evening: Optional[Tuple],
                              night: Optional[Tuple],
                              exact_time_timerange: Optional[int],
                              timezone_str: Optional[str],
                              language: str,
                              extracted_day: Optional[arrow.arrow.Arrow]
                              ) -> Tuple:
        """
        :return:
        """
        self.logger.debug(f"CALLING extract_hours_minutes '{q}', timezone: {timezone_str}, am/pm: {am_pm}, language {language}")
        # start_function = arrow.now()
        # self.logger.debug(f"!!!!!!!!!!!  Timing 10 {(arrow.now() - start_function).microseconds}")

        hour: int = -1
        minute: int = -1

        tokens = q.split()
        token2index = dict((p, i) for i, p in enumerate(tokens))
        tokens, n_indexes, numbers = tokens2numbers(tokens, language)

        # First case: there are numbers
        if len(numbers) == 1:
            self.logger.debug(f"Extractor.extract_hours_minutes: 1 number after separator.")
            if int(numbers[0]) <= 24:
                # "domani alle 3 (del pomeriggio)"
                hour = numbers[0]
                minute = 0
                time_range = self.exact_time_timerange
            elif 100 <= int(numbers[0]) <= 2459:
                hour = int(str(numbers[0])[:-2])
                minute = int(str(numbers[0])[-2:])
                time_range = self.exact_time_timerange
        elif len(numbers) == 3:
            self.logger.debug(f"Extractor.extract_hours_minutes: >=3 ({len(numbers)}) numbers after separator.")
            # "at two thirty-seven => 37"
            self.logger.debug(f"NUMBERS {numbers},  {token2index}")
            if (token2index[str(numbers[1])] + 1 == token2index[str(numbers[2])] and
                    numbers[1] % 10 == 0 and 0 < numbers[2] < 10 and
                    20 < numbers[1] + numbers[2] < 60):
                minute = numbers[1] + numbers[2]
                hour = numbers[0]
                time_range = self.exact_time_timerange
            # "at twenty-two thirty
            elif (token2index[str(numbers[0])] + 1 == token2index[str(numbers[1])] and
                  numbers[0] % 10 == 0 and 0 < numbers[1] < 10 and
                  20 < numbers[0] + numbers[1] < 25):
                hour = numbers[0] + numbers[1]
                minute = numbers[2]
                time_range = self.exact_time_timerange
            else:  # don't understand...
                return None, None
        elif len(numbers) == 2:
            self.logger.debug(f"Extractor.extract_hours_minutes: len(numbers)=2 ({len(numbers)}) number after separator.")

            time_range = self.exact_time_timerange
            # TODO use dictionary!
            if language == 'it':
                meno_pos = token2index.get("meno")
                if meno_pos is not None:
                    self.logger.debug("Found: ora meno minuti")
                    # print(f"=======>   {token2index} ////   {numbers}")
                    if token2index[str(numbers[0])] < meno_pos < token2index[str(numbers[1])]:
                        hour = numbers[0] - 1
                        minute = 60 - numbers[1]
                        time_range = exact_time_timerange
                else:
                    hour = numbers[0]
                    minute = numbers[1]
                    time_range = exact_time_timerange
            elif language == 'es':
                # 15 para las 9 / 15 para la 1
                meno_pos = token2index.get("menos")
                para_pos = token2index.get("para_la")
                if para_pos is None:
                    para_pos = token2index.get("para_las")
                if para_pos is not None:
                    self.logger.debug("Found: minutos para las horas")
                    if token2index[str(numbers[0])] < para_pos < token2index[str(numbers[1])]:
                        # Minutes and hours are inverted
                        hour = numbers[1] - 1
                        minute = 60 - numbers[0]
                        time_range = exact_time_timerange

                elif meno_pos is not None:
                    self.logger.debug("Found: horas menos minutos")
                    # print(f"=======>   {token2index} ////   {numbers}")
                    if token2index[str(numbers[0])] < meno_pos < token2index[str(numbers[1])]:
                        hour = numbers[0] - 1
                        minute = 60 - numbers[1]
                        time_range = exact_time_timerange
                else:
                    hour = numbers[0]
                    minute = numbers[1]
                    time_range = exact_time_timerange
            else:
                hour = numbers[0]
                minute = numbers[1]
                time_range = exact_time_timerange
        elif len(numbers) > 3:
            logging.warning(f"Extractor.extract_hours_minutes: len(numbers)={len(numbers)}, too many.")

        # self.logger.debug(f"!!!!!!!!!!!  Timing 20 {(arrow.now() - start_function).microseconds}")
        # start_function = arrow.now()

        # self.logger.debug(f"hour: {hour}, min: {minute}, AM/PM: '{am_pm}'")
        if hour > -1 and minute > -1:
            if len(am_pm) == 0:
                # Convert night hours to PM
                if 0 <= hour < int(day[0]):
                    self.logger.debug(f"Extractor.extract_hours_minutes: Converting {hour} AM to PM")
                    hour = hour + 12
                # the user says today at 10, and now it's 11. Clearly it must be 22
                if extracted_day is not None:
                    if extracted_day.replace(hour=hour, minute=minute) < arrow.now() and extracted_day.date() == arrow.now(extracted_day.tzinfo).date():
                        am_pm = 'PM'
            else:
                if 13 <= hour <= 24 and am_pm == 'PM':
                    am_pm = ''

        # self.logger.debug(f"!!!!!!!!!!!  Timing 21 {(arrow.now() - start_function).microseconds}")
        # start_function = arrow.now()

        # Compute the time
        if hour >= 0 and minute >= 0:
            extracted_time = dateparser.parse(f"{hour:02d}:{minute:02d}{am_pm}",
                                              settings={'RETURN_AS_TIMEZONE_AWARE': True,
                                                        'TIMEZONE': timezone_str})
        else:
            extracted_time = None

        # self.logger.debug(f"!!!!!!!!!!!  Timing 21.1 {(arrow.now() - start_function).microseconds}")
        # start_function = arrow.now()

        if extracted_time is not None:
            return Extractor.arrow_get(extracted_time), exact_time_timerange

        else:  # No numbers or no time separator, e.g. "oggi pomeriggio alle... boh", "un tavolo per 7 domani", "domani"
            self.logger.info(f"Extractor.extract_hours_minutes: numbers did not work on {q}, try time setters like 'now'. ")
            # self.logger.debug(f"!!!!!!!!!!!  Timing 22 {(arrow.now() - start_function).microseconds}")
            # start_function = arrow.now()

            time_setters = self.dictionary.time_setters(language=language,
                                                        morning=morning,
                                                        lunch=lunch,
                                                        afternoon=afternoon,
                                                        evening=evening,
                                                        night=night,
                                                        exact_time_timerange=exact_time_timerange,
                                                        timezone_str=timezone_str)
            # self.logger.debug(f"!!!!!!!!!!!  Timing 23 {(arrow.now() - start_function).microseconds}")
            # start_function = arrow.now()

            # substitute e.g. "now" with the real time
            hour, minute, time_range = self._extract_time_setters(tokens, time_setters)
            # self.logger.debug(f"!!!!!!!!!!!  Timing 24 {(arrow.now() - start_function).microseconds}")
            # start_function = arrow.now()

            self.logger.debug(f"Extractor.extract_hours_minutes: after _extract_time_setters: {hour:02d}:{minute:02d}{am_pm}, \
                            time_range={time_range}")
        # self.logger.debug(f"!!!!!!!!!!!  Timing 30 {(arrow.now() - start_function).microseconds}")
        # start_function = arrow.now()

        self.logger.debug(f"Extractor.extract_hours_minutes: Hour and minute in the end: {hour}, {minute}")
        if hour == -1:
            assert hour == minute
            if extracted_day is not None and extracted_day.date() == arrow.now(timezone_str).date():  # today, then start from now, not from 8
                time_range = day[2]
                extracted_time = dateparser.parse(arrow.now(timezone_str).format("HH:mm"),
                                                  settings={'RETURN_AS_TIMEZONE_AWARE': True,
                                                            'TIMEZONE': timezone_str})
            else:
                extracted_time = None
        elif hour >= 0 and minute >= 0:  # hour and time are fine
            extracted_time = dateparser.parse(f"{hour:02d}:{minute:02d}",
                                              settings={'RETURN_AS_TIMEZONE_AWARE': True,
                                                        'TIMEZONE': timezone_str})
        else:
            extracted_time = None
        self.logger.debug(f"Extractor.extract_hours_minutes: extracted_time = {extracted_time}, \
                        hour={hour}, minute={minute}, time_range={time_range}")

        # self.logger.debug(f"!!!!!!!!!!!  Timing 40 {(arrow.now() - start_function).microseconds}")
        # start_function = arrow.now()

        if extracted_time is not None:
            return Extractor.arrow_get(extracted_time), time_range
        else:
            return None, None

    def substitute_template_variables(self, s: str, variables: dict) -> str:
        """
        variables = {'PIPPO': 'Topo', 'TIZIO': '', 'ORAZIO': 'Clara'}

        s = 'They are {{PIPPO}}, {{TIZIO=Tizio}}, {{PLUTO=}}, {{MINNI}}, {{ORAZIO=Puzzone}}'

        substitute_template_variables(s, variables)
        'They are Topo, Tizio, , {{MINNI}}, Clara'

        """
        for p in [part.split('}}')[0] for part in s.split("{{")[1:]]:
            sp = p.split("=")
            if len(sp) == 1:
                if variables.get(sp[0]) is not None:
                    if variables.get(sp[0], '') != '':
                        s = s.replace(f"{{{{{sp[0]}}}}}", variables[sp[0]])
            else:
                if variables.get(sp[0]) is not None:
                    if variables.get(sp[0], '') != '':
                        s = s.replace(f"{{{{{sp[0]}={sp[1]}}}}}", variables[sp[0]])
                    else:
                        s = s.replace(f"{{{{{sp[0]}={sp[1]}}}}}", sp[1])
                else:
                    s = s.replace(f"{{{{{sp[0]}={sp[1]}}}}}", sp[1])
        return s
