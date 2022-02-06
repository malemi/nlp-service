import json

import dateparser
import arrow
import numpy as np
import os
from utils.w2n import tokens2numbers
from utils.humanize_arrow import humanize_arrow
import logging
from nlp.dictionary import Dictionary
from langid.langid import LanguageIdentifier, model
from typing import Optional, Tuple, List, Dict
from collections import defaultdict

# logging.basicConfig(level=logging.DEBUG)


# TODO cambiare i return None in return {"result": None, "text": "etc etc"}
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
                 round_to_minutes: int = 5):
        self.round_to_minutes = round_to_minutes
        # Default values:
        self.day = (9, 0, 0)  # from 9am, but time_range=0 bc we don't accept this time -too broad
        self.morning = (9, 0, 4*60)  # dalle 09:00 alle 13:00 (+4 ore)
        self.lunch = (12, 30, 2.5*60)
        self.afternoon = (15, 0, 4*60)
        self.evening = (19, 30, 4*60)
        self.night = (21, 0, 3*60)
        self.exact_time_timerange = 15  # "Alle 5 e mezza" => (17, 30, 30)
        self.am_pm = ""

        self.dictionary = Dictionary()
        self.entities_accepted = {"FIRST_NAME",
                                  "FIRST_NAME_LONG_TEXT",
                                  "DATETIME",
                                  "TIME",
                                  "PEOPLE_NUMBER",
                                  "URGENCY"}

        self.language_accepted = {
            'it',
            'en',
            'fr',
            'es'
        }

        self.max_ngrams = 3

        self.identifier = LanguageIdentifier.from_modelstring(model, norm_probs=True)
        # From https://github.com/philipperemy/name-dataset
        firstname_file = os.environ.get("FIRST_NAMES", "./data/first_names.all.txt")
        with open(firstname_file) as f:
            self.first_names_all = set(f.read().split("\n"))

        self.first_names_lang = {}
        for l in self.language_accepted:
            with open(f"./data/first_names.{l}.txt") as f:
                self.first_names_lang[l] = set([w.lower() for w in f.read().split("\n")])
        self.intent_ngrams = {}
        with open("./data/intent_training_data.json") as f:
            self.intent_ngrams = json.load(f)

        # P ( intent | ngram, language) = ngram_intent_probabilities_language[language][ngram]
        self.ngram_intent_probabilities_language = {}
        for l in self.language_accepted:
            if self.intent_ngrams.get(l) is not None:
                self.ngram_intent_probabilities_language[l] = self.__preprocess_intent_ngrams(language=l)

        # Sometimes an extraction can clean the query, eg "Tomorrow for two people" in "PEOPLE_NUMBER"
        # becomes tomorrow
        # TODO Cancellare?
        self.cleaned_q = None

        logging.info(f"Imported {len(self.first_names_all)} names.")

        logging.debug("Extractor instantiated.")

    def extract_entities(self, q: str,
                         language: str,
                         entity_types: Optional[Tuple] = None,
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
                         produce_calendar_links: bool = False
                         ) -> dict[str, Optional[dict]]:
        """
        * Set the language
        * Get all entities, filtered in case entities is not None


        :return:  # {"DATE": ["2014-05-11", "2020-11-01"], "FIRST_NAME": ["John"], "DETECTED_LANGUAGE": ["it"]}
        """
        language = language[:2]
        if language not in self.language_accepted:
            return {"result": None, "text": f"Language '{language}' not supported"}
        result = dict()
        self.cleaned_q = q
        if detect_language:
            lan, conf = self.identifier.classify(q)
            if language != lan and conf > 0.95:
                language = lan
                result = {"LANGUAGE": [language], "LANGUAGE_CHANGED": True}
            else:
                result = {"LANGUAGE": [language], "LANGUAGE_CHANGED": False}
        else:
            language = language[:2]

        if entity_types is None:
            entities_analyze = self.entities_accepted
        else:
            entities_analyze = self.entities_accepted.intersection(set(entity_types))

        logging.debug(f"extract_entities - entities to be analyzed: {entities_analyze}")
        if len(entities_analyze) == 0:
            return {"result": None, "text": f"Dont know how to extract entity {entity_types}"}

        if "FIRST_NAME" in entities_analyze:
            extraction = self.extract_first_name(q=q,
                                                 language=language,
                                                 use_indicator=False)
            if extraction is not None:
                result.update(extraction)
        if "FIRST_NAME_LONG_TEXT" in entities_analyze:
            extraction = self.extract_first_name(q=q,
                                                 language=language,
                                                 use_indicator=True)
            if extraction is not None:
                result.update(extraction)
        if "EXTRACT_INTENT" in entities_analyze:
            extraction = self.extract_intent(q=q,
                                             language=language)
            if extraction is not None:
                result.update(extraction)
        if "PEOPLE_NUMBER" in entities_analyze:
            # look for "... *per* 3 persone" only if we expect something else with numbers
            look_for_indicator = "TIME" in entities_analyze or "DATETIME" in entities_analyze
            extraction = self.extract_people_number(q=q,
                                                    look_for_indicator=look_for_indicator,
                                                    language=language)
            if extraction is not None:
                result.update(extraction)

        if "DATETIME" in entities_analyze:
            extraction = self.extract_datetime(q=self.cleaned_q,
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
                                               am_pm=am_pm
                                               )
            if extraction is not None:
                result.update(extraction)
        if "TIME" in entities_analyze:
            extraction = self.extract_datetime(q=self.cleaned_q,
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
            if extraction is not None:
                result.update(extraction)

        if len(result) > 0:
            return {"result": result, "text": f"Extraction of entities worked"}
        else:
            return {"result": None, "text": f"Extraction of entities did not work"}

    def extract_people_number(self, q: str,
                              look_for_indicator: bool,
                              language: str) -> Optional[dict]:
        """

        :param q:
        :param look_for_indicator: look for ".... *per* tre persone". True if it's used with other extractor "alle 7 per 3"
        :param language:
        :return:
        """
        logging.info(f"Called extract_people_number with query '{q}'")
        n_people = None
        logging.debug(f"PEOPLE: q prima: {q}")
        # for the replacement, better be sure there is only a single space as separator
        q = ' '.join(q.lower().split())
        for k, v in self.dictionary.people_string_replace(language).items():
            q = q.replace(k, v)
        logging.debug(f"q dopo: {q}")

        tokens = q.split()
        tokens, n_indexes, numbers = tokens2numbers(tokens, language)
        token2index = dict((p, i) for i, p in enumerate(tokens))
        indicator = self.dictionary.for_n_people_indicators(language=language)
        if len(n_indexes) > 0:
            if token2index.get(indicator) is not None:
                n_people_indexes = [n for n in n_indexes if n > token2index[indicator] and n <= token2index[indicator] + 1]
                if len(n_people_indexes) > 0:
                    n_people = tokens[n_people_indexes[0]]
                    if n_people is not None:
                        tokens[token2index[indicator]] = ''
                        tokens[token2index[n_people]] = ''
                        self.cleaned_q = ' '.join(tokens)
            else:
                if not look_for_indicator:
                    n_people = tokens[n_indexes[0]]
                else:
                    return None

        if n_people is not None:
            return {"NUMBER_OF_PEOPLE": n_people}
        else:
            return None

    def __preprocess_intent_ngrams(self, language: str):
        """
        P(I | n) = P (n | I) x P(I) / P(n)

        compute:

        * ngram_count = {ngram: count}
        * n_ngrams_count = {n: total n-grams for each n}
        * ngram_intent_count = {ngram: {intent: count}}
        * intent_sentences = {intent: sentences for this intent}
        * total_sentences

        P (n | I) = count in this intent / total count for n = ngram_intent_count[ngram][intent] / n_ngrams_count[n]
        P (I) = intent_sentences[intent] / total_sentences
        P (n) = ngram_count[ngram] / n_ngrams_count [n]

        P(I | n) = ngram_intent_count[ngram][intent] / n_ngrams_count[n] * intent_sentences[intent]  / total_sentences  * n_ngrams_count[n] / ngram_count[ngram] =
                 = ngram_intent_count[ngram][intent] * intent_sentences[intent]  / total_sentences / ngram_count[ngram]

        """
        intents = self.intent_ngrams[language].keys()
#            ["urgency", "not_urgency", "callback", "pain", "appointment_forgotten", "appointment_create", "appointment_cancel", "appointment_change", "quotation", "opening_time"]

        ngram_count = defaultdict(int)   # {ngram: count}
        n_ngrams_count = defaultdict(int)     # {n: total n-grams for each n}
        ngram_intent_count: Dict[str, defaultdict] = {}  # {ngram: {intent: count}}
        intent_sentences = defaultdict(int)  # {intent: sentences for this intent}
        total_sentences: int = 0
        all_ngrams = set()

        for intent in intents:
            for s in self.intent_ngrams[language][intent]:
                intent_sentences[intent] += 1
                total_sentences += 1
                n_ngrams = self._extract_ngrams(q=s, language=language)
                for n, ngrams in n_ngrams.items():
                    for ngram in ngrams:
                        all_ngrams.add(ngram)
                        ngram_count[ngram] += 1
                        n_ngrams_count[n] += 1
                        ngram_intent_count.setdefault(ngram, defaultdict(int))[intent] += 1

        probability = {}
        for ngram in all_ngrams:
            for intent in intents:
                # P ( I | ngram)
                probability.setdefault(ngram, {})[intent] = ngram_intent_count[ngram][intent] * intent_sentences[intent] / total_sentences / ngram_count[ngram]

        return probability

    @staticmethod
    def conjunction(l: list):
        """
        Union of probabilities

        :param l:
        :return: 1 - (1 - l[0]) * (1 - l[1]) * (1 - l[2]) ...
        """
        probabilities = np.array([], dtype=np.float32)
        # Precision problems
        # for p in l:
        #     probabilities = np.append(probabilities, 1. - p)
        #     return 1. - probabilities.prod()
        l = [p for p in l if p > 0.0]

        if len(l) == 1:
            return l[0]
        else:
            return Extractor.conjunction(l[1:]) - l[0]*Extractor.conjunction(l[1:])

    def _extract_ngrams(self, q: str, language: str) -> dict[int, list[str]]:
        """
        Returns n_grams from 1 to max_ngrams
        :param q: "1 2 3 4 5"
        :return:  {
                   1: ['1', '2', '3', '4', '5', '6'],
                   2: ['1_2', '2_3', '3_4', '4_5'],
                   3: ['1_2_3', '2_3_4', '3_4_5'],
                   4: ['1_2_3_4', '2_3_4_5'],
                   5: ['1_2_3_4_5']
                   }
        """
        language = language[:2].lower()
        q = q.replace("'", " ").replace('"', " ").replace(',', " ").replace('.', " ").replace('-', " ").replace(';', " ").lower()
        ngrams = {1: [t for t in q.split() if t not in self.dictionary.excluded_words(language=language)]}
        for i, t in enumerate(ngrams[1]):
            for ng in range(2, self.max_ngrams):
                if i < len(ngrams[1]) - ng:
                    seed = t
                    for l in range(1, ng):
                        seed += "_" + ngrams[1][i+l]
                    ngrams.setdefault(ng, []).append(seed)
        return ngrams

    def extract_intent(self, q: str, language: str):
        n_ngrams = self._extract_ngrams(q=q, language=language)
        # When we encounter a positive in the n-grams set this increases
        # the probability that the intent must be considered.
        # Specifically, as usual
        # P(I | n) = P (n | I) x P(I) / P(n)
        probabilities_list = {}  # {intent: [P(intent | ngram1), P(intent | ngram2), ...]}

        for n, ngrams in n_ngrams.items():
            for ngram in ngrams:
                if self.ngram_intent_probabilities_language.get(language, {}).get(ngram) is not None:
                    for intent, p in self.ngram_intent_probabilities_language[language][ngram].items():
                        probabilities_list.setdefault(intent, []).append(p)
        probabilities = {}  # {intent: probability}
        print(f"Probabilities list {probabilities_list}")
        for intent, pl in probabilities_list.items():
            probabilities[intent] = Extractor.conjunction(pl)

        return probabilities

    def extract_first_name(self, q: str, language: str, use_indicator: bool=False) -> Optional[dict]:
        """

        :param q:
        :param language:
        :param use_indicator: look for "sono ...", "mi chiamo..."
        :return:  {"FIRST_NAME": "John"}
        """
        # TODO The file must have optional columns with each language pronunciation.
        #  For instance "Ludimilla" is pronounced "Lugimila", therefore will have:
        #  name, it
        #  Ludimilla, Lugimila
        logging.info(f"Called extract_first_name with query '{q}', language: {language}")
        language = language[:2].lower()
        logging.debug(f"q prima: {q}")
    # for the replacement, better be sure there is only a single space as separator
        q = ' '.join(q.replace('-', ' ').replace(';', ' ').replace(',', ' ').replace(':', ' ').replace('.', ' ').replace("’", " ").split()).lower()
        for k, v in self.dictionary.first_name_string_replace(language).items():
            q = q.replace(k, v)
        logging.debug(f"q dopo: {q}")
        tokens = q.lower().split()
        token2index = dict((p, i) for i, p in enumerate(tokens))
        result = None
        if not use_indicator:
            names = [w for w in tokens if w in self.first_names_all]
            result = names[0]
        else:
            names = [w for w in tokens if w in self.first_names_lang[language]]
            for indicator, name_position in self.dictionary.first_name_indicators(language).items():
                if token2index.get(indicator) is not None:
                    distance_name_indicator = {}
                    for name in names:
                        if name_position > 0 and token2index.get(name) > token2index.get(indicator):
                            if token2index.get(name) - token2index.get(indicator) <= name_position:
                                distance_name_indicator[abs(token2index.get(name) - token2index.get(indicator))] = name
                            else:
                                continue
                        elif name_position < 0 and token2index.get(name) < token2index.get(indicator):
                            if token2index.get(indicator) - token2index.get(name) >= name_position:
                                distance_name_indicator[abs(token2index.get(name) - token2index.get(indicator))] = name
                            else:
                                continue
                        else:
                            continue
                    try:
                        result = distance_name_indicator[min(distance_name_indicator.keys())]
                        break
                    except ValueError:
                        # ValueError: min() arg is an empty sequence
                        result = None

        if result is None:
            return None
        else:
            return {"FIRST_NAME": result.capitalize()}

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
        logging.debug(f"Called _substitute_day_setters_dateparser with language {language}")

        for s, value in self.dictionary.day_setters_substitute(language).items():
            if s in tokens:
                ag = Extractor.arrow_get(dateparser.parse(value,
                                                          languages=[language],
                                                          settings={'RETURN_AS_TIMEZONE_AWARE': True})
                                         )
                if ag is not None:
                    logging.debug(f"Temporal adverb {s} at position {token2index[s]}")
                    return ag.to(timezone_str), token2index[s]
        return None, -1

    def _substitute_time_setters_dateparser(self, tokens: List,
                                           token2index: dict,
                                           language: Optional[str],
                                           timezone_str: str) -> (Optional[arrow.arrow.Arrow], int):
        """
        _extract_day("dopo domani", d=self.day_setters)

        :param q:
        :param d:
        :param language:

        """
        logging.debug(f"Called _substitute_time_setters_dateparser  with language {language}")

        for s, value in self.dictionary.time_setters_substitute(language).items():
            if s in tokens:
                ag = Extractor.arrow_get(dateparser.parse(value,
                                                          languages=[language],
                                                          settings={'RETURN_AS_TIMEZONE_AWARE': True})
                                         )
                if ag is not None:
                    logging.debug(f"Temporal adverb {s} at position {token2index[s]}")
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
        # logging.debug(f"_extract_time_range: d={d}")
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
                         am_pm: str = "",
                         produce_calendar_links: bool = False
                         ) -> Optional[dict]:
        """
        Extract a date, a time and assign a range of validity in minutes.

        E.g. (running the 19th of, May 2020)

        "oggi"                                  ->  2020-05-29 08:00, 16 hours
        "domani pomeriggio"                     ->  2020-05-20 15:00, 4 hours
        "dopodomani sera alle 7 e un quarto     ->  2020-05-21 19:15, 30 minutes

        """
        logging.info(f"Called extract_datetime with query '{q}' ")
        if day_start_hour is None:
            day_start_hour = self.day[0]
        if day_start_minutes is None:
            day_start_minutes = self.day[1]
        if day_timerange is None:
            day_timerange = self.day[2]
        day = (day_start_hour, day_start_minutes, day_timerange)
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

        logging.debug(f"q prima: {q}")
        # for the replacement, better be sure there is only a single space as separator
        q = ' '.join(q.replace('-', ' ').replace(';', ' ').replace(',', ' ').replace(':', ' ').split()).lower()
        for k, v in self.dictionary.time_string_replace(language).items():
            q = q.replace(k, v)
        logging.debug(f"q dopo: {q}")

        tokens = q.split()
        # We could have {'t': [i1, i2], ...} because words could be repeated,
        # but we are dealing with short sentences
        token2index = dict((p, i) for i, p in enumerate(tokens))
        tokens, n_indexes, numbers = tokens2numbers(tokens, language)
        logging.debug(f"Tokens, index of numbers, numbers after tokens2numbers: {tokens}, {n_indexes}, {numbers}")
        # Disambiguation btw am and pm can happen before indication of the time,
        # e.g.  "tomorrow morning at 5"
        if am_pm == "":
            for s in self.dictionary.am_pm(language).keys():
                if s in tokens:
                    logging.debug(f"TROVATO {s}")
                    am_pm = self.dictionary.am_pm(language)[s]
                    logging.debug(f"Settato am/pm a {am_pm}")
                    break
        # Look for other indications ("alle 4", "pomeriggio"...)
        # There are numbers and there is a time separator ("alle", "at")
        time_separators = list(set(tokens).intersection(self.dictionary.day_time_separator(language)))
        # is there day or days?
        date_indicator_presence = False
        date_indicator_position = -1
        for time_indicator in list(self.dictionary.date_indicator(language)):
            if time_indicator in tokens:
                date_indicator_presence = True
                date_indicator_position = token2index[time_indicator]
                logging.debug(f"Found date_indicator {date_indicator_presence} at position {date_indicator_position}")
                break


        # is there hour / hours / minutes etc?
        time_indicator_presence = len(set(tokens).intersection(self.dictionary.time_indicator(language))) > 0
        logging.debug(f"time_indicator_presence: {time_indicator_presence}")

        extracted_day = None
        extracted_time = None
        fix_past_future = False  # Try to fix when extracted dates are in the past but should bein the future (e.g. "1 january")
        time_range: Optional[float] = None
        numbers = []  # Numbers in the query

        final_datetime: Optional[arrow.arrow] = None
        humanized_datetime: Optional[str] = None
        weekday_found: Optional[str] = None
        month_found: Optional[str] = None
        weekday_position: int = -1
        past_adverb_position: int = -1
        this_week_adverb_position: int = -1
        next_week_adverb_position: int = -1
        day_setter_adverb_position: int = -1
        month_position: int = -1
        time_separator_position: int = -1
        # When start looking for time information? If we know nothing, we start from
        # beginning. Then if we find dates etc we put this int forward
        time_start_position: int = 0

        #
        # Look for adverbs (TODO a function like for numbers)
        #
        # past_adverb_list
        day_adverb_positions = []
        for adv in self.dictionary.past_adverb_list(language):
            adv_pos = token2index.get(adv)
            if adv_pos is not None:
                past_adverb_position = adv_pos
                day_adverb_positions.append(past_adverb_position)
                break

        # this_week_adverb_list
        for adv in self.dictionary.this_week_adverb_list(language):
            this_week_adverb_position_temp = token2index.get(adv)
            if this_week_adverb_position_temp is not None:
                this_week_adverb_position = this_week_adverb_position_temp
                day_adverb_positions.append(this_week_adverb_position)

        # next_week_adverb_list
        for adv in self.dictionary.next_week_adverb_list(language):
            next_week_adverb_position_temp = token2index.get(adv)
            if next_week_adverb_position_temp is not None:
                next_week_adverb_position = next_week_adverb_position_temp
                day_adverb_positions.append(next_week_adverb_position)

        # Let's see if there are "altroieri", "ieri" etc.
        # If so just set the day.
        if extract_date:
            extracted_day, day_setter_adverb_position = self._substitute_day_setters_dateparser(tokens=tokens,
                                                                                                token2index=token2index,
                                                                                                language=language,
                                                                                                timezone_str=timezone_str)
            day_adverb_positions.append(day_setter_adverb_position)
            logging.debug(f"extracted_day from _substitute_day_setters_dateparser: {extracted_day}")
            fix_past_future = False

        # try with number + month (and if there was any weekday is not considered)
        # We have excluded "next monday" and "last monday"
        # Let's see if there is number + month, without considering weekday (ppl often say 'monday 27 february' even when the 27 feb is not monday)
        if extract_date and not extracted_day:
            logging.debug("Trying with number + month")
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
                                    logging.debug(f"EXTRACTED DAY: Found through number and month {extracted_day}")

        # look for weekday
        # "martedi prossimo / passato" or "next tuesday" are not understood by parse,
        # They are always in the past
        # day might be extracted by other methods, but we still need the position of weekday
        if extract_date:
            for wd in self.dictionary.week_days(language):
                weekday_position_temp = token2index.get(wd)
                if weekday_position_temp is not None:
                    weekday_position = weekday_position_temp
                    weekday_found = wd
                    logging.debug(f"Found week day ({weekday_found}).")
                    if extracted_day is None:
                        extracted_day = Extractor.arrow_get(dateparser.parse(wd,
                                                                             languages=[language],
                                                                             settings={'RETURN_AS_TIMEZONE_AWARE': True}),
                                                            timezone_str)
                        fix_past_future = True
                        if extracted_day is not None:
                            logging.debug(f"EXTRACTED DAY: Found through day of the week {extracted_day}")

        # no past/future, no day and month, but there is a weekday: add a week anyway
        # Last hope: just "Monday"
        # if extracted_day is None and weekday_found is not None and extract_date:
        #     extracted_day = Extractor.arrow_get(dateparser.parse(weekday_found,
        #                                                          languages=[language],
        #                                                          settings={
        #                                                              'RETURN_AS_TIMEZONE_AWARE': True}),
        #                                         timezone_str)
        #     if extracted_day is not None:
        #         fix_past_future = True
        #         logging.debug(f"EXTRACTED DAY: Found through day of the week {extracted_day}")

        # parse does understand "in 1 day" but not "in 1 day at 5"
        if date_indicator_presence and extract_date:
            if len(time_separators) > 0:
                q_just_date = ' '.join([t for i, t in enumerate(tokens) if i < token2index[time_separators[0]]])
            else:
                q_just_date = ' '.join(tokens)
            logging.debug(f"q_just_date: {q_just_date}")
            extracted_day: arrow.arrow.Arrow = Extractor.arrow_get(dateparser.parse(q_just_date,
                                                                                    languages=[language],
                                                                                    settings={'RETURN_AS_TIMEZONE_AWARE': True}),
                                                                   timezone_str)
            if extracted_day is not None:
                fix_past_future = True

        logging.debug(f"weekday_position: {weekday_position}, past_adverb_position: {past_adverb_position}, "
                      f"this_week_adverb_position: {this_week_adverb_position}, next_week_adverb_position: {next_week_adverb_position},"
                      f"month_position: {month_position}")

        if extracted_day is not None and fix_past_future:
            # check the past
            if past_adverb_position > -1:
                logging.debug(
                    f"Found past temporal adverb ({tokens[past_adverb_position]}) and day ({extracted_day}).")
                while extracted_day >= arrow.utcnow():
                    extracted_day = extracted_day.shift(weeks=-1)
            # check future (this week)
            elif this_week_adverb_position > -1:
                logging.debug(
                    f"Found future this week temporal adverb ({tokens[this_week_adverb_position]}) and day ({extracted_day}).")
                while extracted_day <= arrow.utcnow():
                    if month_found:
                        extracted_day = extracted_day.shift(years=1)
                    else:
                        extracted_day = extracted_day.shift(weeks=1)
            # check future (next week)
            elif next_week_adverb_position > -1:
                logging.debug(
                    f"Found future next week temporal adverb ({tokens[next_week_adverb_position]}) and day ({extracted_day}).")
                while extracted_day.shift(weeks=-1) <= arrow.utcnow():
                    if month_found:
                        extracted_day = extracted_day.shift(years=1)
                    else:
                        extracted_day = extracted_day.shift(weeks=1)
            # If there is nothing, always take the closest in the future
            else:
                logging.debug(
                    f"No temporal adverb, but day ({extracted_day}), bring eventually to the future.")
                while extracted_day <= arrow.utcnow():
                    if month_found:
                        extracted_day = extracted_day.shift(years=1)
                    else:
                        extracted_day = extracted_day.shift(weeks=1)

        if extract_date:
            logging.debug(f"extracted_day: {extracted_day}, time_indicator_presence: {time_indicator_presence}, time_separators: {time_separators}")

            logging.debug(f"Time separators: {time_separators}")
            logging.debug(f"n_indexes: {n_indexes}, time_separators: {time_separators}, extract_date: {extract_date}")

            # Now we need to separate the "date" part from the "time" part
            max_date_term_position = max(weekday_position, this_week_adverb_position, past_adverb_position,
                                         month_position, next_week_adverb_position, day_setter_adverb_position,
                                         date_indicator_position)
            logging.debug(f"max_date_term_position: {max_date_term_position}")
        else:
            max_date_term_position = 0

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
            time_start_position = max_date_term_position + 1

        logging.debug(f"\n\nTime analysis starts at index: {time_start_position} of {tokens} ({time_separator_position})")
        time_query = ' '.join(tokens[time_start_position:])
        logging.debug(f"TIME QUERY: {time_query}")
        if time_start_position >= len(tokens):
            logging.debug("Nothing left for time analysis.")
            extracted_time = None
        else:
            extracted_time, time_range = self.extract_hours_minutes(q=time_query,
                                                                    am_pm=am_pm,
                                                                    day=day,
                                                                    morning=morning,
                                                                    lunch=lunch,
                                                                    afternoon=afternoon,
                                                                    evening=evening,
                                                                    night=night,
                                                                    exact_time_timerange=exact_time_timerange,
                                                                    timezone_str=timezone_str,
                                                                    language=language,
                                                                    extracted_day=extracted_day
                                                                    )
            logging.debug(f"extracted_day: {extracted_day}, extracted_time: {extracted_time}, time_range: {time_range}")

        # extracted day = 1
        #       extracted_time = 0 (for now should not happen) return day but fewer humanized
        #       extracted_time = 1 fine
        # extracted day = 0
        #       extracted_time = 0 return 0
        #       extracted_time = 1 return just the time
        #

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
                    result_google_calendar_link = f"https://calendar.google.com/calendar/render?action=TEMPLATE&dates={extracted_datetime_arrow.to('utc').format('YYYYMMDDTHHmm')}00Z%2F{extracted_datetime_arrow.to('utc').format('YYYYMMDDTHHmm')}00Z"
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
                        result_google_calendar_link = f"https://calendar.google.com/calendar/render?action=TEMPLATE&dates={extracted_datetime_arrow.to('utc').format('YYYYMMDDTHHmm')}00Z%2F{extracted_datetime_arrow.to('utc').format('YYYYMMDDTHHmm')}00Z"
                        microsoft_params = f"enddt={extracted_datetime_arrow.shift(minutes=time_range).to('utc').format('YYYY-MM-DD')}T{extracted_datetime_arrow.shift(minutes=time_range).to('utc').format('HH')}%3A{extracted_datetime_arrow.shift(minutes=time_range).to('utc').format('mm')}%3A00%2B00%3A00&path=%2Fcalendar%2Faction%2Fcompose&rru=addevent&startdt={extracted_datetime_arrow.to('utc').format('YYYY-MM-DD')}T{extracted_datetime_arrow.to('utc').format('HH')}%3A{extracted_datetime_arrow.to('utc').format('mm')}%3A00%2B00%3A00"
                        # Add: &body=DESCRIPTION&location=LOCATION&subject=TITLE
                        result_outlook_calendar_link = f"https://outlook.office.com/calendar/0/deeplink/compose?{microsoft_params}"
                        result_ms365_calendar_link = f"https://outlook.office.com/calendar/0/deeplink/compose?{microsoft_params}"

            else:
                return None

        result = {}

        if result_final_datetime is not None:
            result.update({"DATETIME": result_final_datetime})
        if result_final_datetime_utc is not None:
            result.update({"DATETIME_UTC": result_final_datetime_utc})
        if result_just_date is not None:
            result.update({"JUST_DATE": result_just_date})
        if result_just_time is not None:
            result.update({"JUST_TIME": result_just_time})
        if result_to_time is not None:
            result.update({"TO_TIME": result_to_time})
        if result_time_range_minutes is not None:
            result.update({"TIME_RANGE_MINUTES": result_time_range_minutes})
        if result_humanized_datetime is not None:
            result.update({"HUMANIZED_DATETIME": result_humanized_datetime})
        if result_humanized_just_time is not None:
            result.update({"HUMANIZED_JUST_TIME": result_humanized_just_time})
        if result_humanized_just_date is not None:
            result.update({"HUMANIZED_JUST_DATE": result_humanized_just_date})
        if result_google_calendar_link is not None:
            result.update({"GOOGLE_CALENDAR_LINK": result_google_calendar_link})
        if result_ms365_calendar_link is not None:
            result.update({"MS365_CALENDAR_LINK": result_ms365_calendar_link})
        if result_outlook_calendar_link is not None:
            result.update({"OUTLOOK_CALENDAR_LINK": result_outlook_calendar_link})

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
        logging.debug(f"CALLING extract_hours_minutes '{q}', timezone: {timezone_str}, am/pm: {am_pm}, language {language}")
        hour: int = -1
        minute: int = -1

        tokens = q.split()
        token2index = dict((p, i) for i, p in enumerate(tokens))
        tokens, n_indexes, numbers = tokens2numbers(tokens, language)

        extracted_time = Extractor.arrow_get(dateparser.parse(" ".join(tokens),
                                             languages=[language],
                                             settings={'RETURN_AS_TIMEZONE_AWARE': True})
                            )
        if extracted_time is not None and extracted_time.date() == arrow.utcnow().date():
            logging.debug(f"Time extracted with a simple dateparser.parse: {extracted_time}")
            return extracted_time, exact_time_timerange

        extracted_time, position = self._substitute_time_setters_dateparser(tokens=tokens,
                                                                            token2index=token2index,
                                                                            language=language,
                                                                            timezone_str=timezone_str)

        # dateparser produces a lot of false positive, eg "7" means 7th of the momth.
        if extracted_time is not None and extracted_time.date() == arrow.utcnow().date():
            logging.debug(f"Time extracted through _substitute_time_setters_dateparser: {extracted_time}")
            return extracted_time, exact_time_timerange

        # First case: there are numbers

        if len(numbers) == 1:
            logging.debug(f"Extractor.extract_hours_minutes: 1 number after separator.")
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
            logging.debug(f"Extractor.extract_hours_minutes: >=3 ({len(numbers)}) numbers after separator.")
            # "at two thirty seven => 37"
            print(f"NUMBERS {numbers},  {token2index}")
            if (token2index[str(numbers[1])] + 1 == token2index[str(numbers[2])] and
                    numbers[1] % 10 == 0 and 0 < numbers[2] < 10 and
                    20 < numbers[1] + numbers[2] < 60):
                minute = numbers[1] + numbers[2]
                hour = numbers[0]
                time_range = self.exact_time_timerange
            # "at twenty two thirty
            elif (token2index[str(numbers[0])] + 1 == token2index[str(numbers[1])] and
                    numbers[0] % 10 == 0 and 0 < numbers[1] < 10 and
                    20 < numbers[0] + numbers[1] < 25):
                hour = numbers[0] + numbers[1]
                minute = numbers[2]
                time_range = self.exact_time_timerange
            else:  # don't understand...
                return None, None
        elif len(numbers) == 2:
            logging.debug(f"Extractor.extract_hours_minutes: len(numbers)=2 ({len(numbers)}) number after separator.")

            time_range = self.exact_time_timerange
            # TODO use dictionary!
            if language == 'it':
                meno_pos = token2index.get("meno")
                if meno_pos is not None:
                    logging.debug("Found: ora meno minuti")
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
                    logging.debug("Found: minutos para las horas")
                    if token2index[str(numbers[0])] < para_pos < token2index[str(numbers[1])]:
                        # Minutes and hours are inverted
                        hour = numbers[1] - 1
                        minute = 60 - numbers[0]
                        time_range = exact_time_timerange

                elif meno_pos is not None:
                    logging.debug("Found: horas menos minutos")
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

        logging.debug(f"AM/PM: '{am_pm}'")
        if len(am_pm) == 0:
            # Convert night hours to PM
            if 0 <= hour < int(day[0]):
                logging.debug(f"Extractor.extract_hours_minutes: Converting {hour} AM to PM")
                hour = hour + 12
        else:
            if 13 <= hour <= 24 and am_pm == 'PM':
                am_pm = ''

        # Compute the time
        extracted_time = dateparser.parse(f"{hour:02d}:{minute:02d}{am_pm}",
                                          settings={'RETURN_AS_TIMEZONE_AWARE': True,
                                                    'TIMEZONE': timezone_str})
        if extracted_time is not None:
            return Extractor.arrow_get(extracted_time), exact_time_timerange

        else:  # No numbers or no time separator, e.g. "oggi pomeriggio alle... boh", "un tavolo per 7 domani", "domani"
            logging.info(f"Extractor.extract_hours_minutes: numbers did not work on {q}, try time setters like 'now'. ")
            time_setters = self.dictionary.time_setters(language=language,
                                                        morning=morning,
                                                        lunch=lunch,
                                                        afternoon=afternoon,
                                                        evening=evening,
                                                        night=night,
                                                        exact_time_timerange=exact_time_timerange,
                                                        timezone_str=timezone_str)

            # substitute e.g. "now" with the real time
            hour, minute, time_range = self._extract_time_setters(tokens, time_setters)
            logging.debug(f"Extractor.extract_hours_minutes: after _extract_time_setters: {hour:02d}:{minute:02d}{am_pm}, \
                            time_range={time_range}")

        logging.debug(f"Extractor.extract_hours_minutes: Hour and minute in the end: {hour}, {minute}")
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
        logging.debug(f"Extractor.extract_hours_minutes: extracted_time = {extracted_time}, \
                        hour={hour}, minute={minute}, time_range={time_range}")
        if extracted_time is not None:
            return Extractor.arrow_get(extracted_time), time_range
        else:
            return None, None

    # END extract_hours_minutes



