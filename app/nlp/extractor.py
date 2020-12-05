from typing import Optional, Tuple
# from spacy.lang.en import English
# from spacy.lang.it import Italian
from langid.langid import LanguageIdentifier, model
import dateparser
import arrow
from dateutil import tz
import re
import os
# import datetime
from utils.w2n import tokens2numbers
from utils.humanize_arrow import humanize_arrow
from collections import OrderedDict
import logging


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
    def __init__(self, timezone_str: str = 'Europe/Rome',
                 round_to_minutes=10):
        self.timezone_str = timezone_str
        self.round_to_minutes = round_to_minutes
        self.day = (9, 0, 0)  # from 9am, but time_range=0 bc we don't accept this time -too broad
        self.morning = (9, 0, 4*60)  # dalle 09:00 alle 13:00 (+4 ore)
        self.lunch = (12, 30, 2.5*60)
        self.afternoon = (15, 0, 4*60)
        self.evening = (19, 30, 4*60)
        self.night = (21, 0, 3*60)
        self.exact_time_timerange = 30  # "Alle 5 e mezza" => (17, 30, 30)

        self.entity_func = {"FIRST_NAME": self.extract_first_name,
                            "DATETIME": self.extract_datetime,
                            "TIME": self.extract_time}

        #self.nlp = {"it": Italian(), "en": English()}

        self.language = None

        self.identifier = LanguageIdentifier.from_modelstring(model, norm_probs=True)
        # From https://github.com/philipperemy/name-dataset
        firstname_file = os.environ.get("FIRST_NAMES", "./data/first_names.all.txt")
        with open(firstname_file) as f:
            self.first_names = set(f.read().split("\n"))

        # TODO put in separate files
        self.week_days = {"it": ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica",
                                 "lunedi", "martedi", "mercoledi", "giovedi", "venerdi",
                                 "lunedí", "martedí", "mercoledí", "giovedí", "venerdí"],
                          "en": ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"],
                          "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi" "dimanche"],
                          }

        self.past_adverb_list = {"it": ["scorso", "passatp", "scorsa", "passata"],
                                 "en": ["past", "last"],
                                 "fr": ["dernière"]
                                 }

        self.time_string_replace = {"it": {"domattina": "domani mattina",
                                           "stasera": "oggi sera",
                                           "stamattina": "oggi mattina",
                                           "mezzora": "30 minuti",
                                           "Mezz'ora": "30 minuti",
                                           "un'oretta": "1 ora", "un'ora": "1 ora",
                                           "un oretta": "1 ora", "un ora": "1 ora",
                                           "un giorno": "1 giorno", "una decina di": "10", "una dozzina di": "12",
                                           "una ventina di": "20", "una trentina di": "30",
                                           "una quarantina di": "40", "una manciata di": "15",
                                           "una settimana": "1 settimana", "un minuto": "1 minuto",
                                           "e un quarto": "e 15", "e 1 quarto": "e 15",
                                           "e mezza": "e 30", "e mezzo": "e 30",
                                           "e tre quarti": "e 45",
                                           "e 3 quarti": "e 45", "questora": "adesso",
                                           "quest'ora": "adesso", "stessa ora": "adesso",
                                           "il prima possibile": "adesso", "subito": "adesso",
                                           "all'una": "alle 1",
                                           "a mezzanotte": "alle ore 23 e 59",
                                           "a mezza notte": "alle ore 23 e 59",
                                           "a mezzogiorno": "alle ore 12 00 PM",
                                           "a mezzo giorno": "alle ore 12 00 PM"},
                                    "en": {},
                                    "fr": {}}

        self.months = {"it": ["gennaio", "febbraio",
                              "marzo", "aprile", "maggio", "giugno",
                              "luglio", "agosto", "settembre",
                              "ottobre", "novembre", "dicembre"],
                       "en": ["january", "february", "march",
                              "april", "may", "june", "august",
                              "september", "october", "november", "december"],
                       "fr": ["janvier", "février", "mars",
                              "avril", "mai", "juin", "août",
                              "septembre", "octobre", "novembre", "décembre"]}

        self.day_setters = {"it": OrderedDict({"altroieri": "2 giorni fa", "altro ieri": "2 giorni fa", "l'altro ieri": "2 giorni fa",
                                   "ieri": "ieri", "oggi": "oggi",
                                   "dopo domani": "tra 2 giorni", "dopodomani": "tra 2 giorni",
                                   "domani": "domani"
                                   }),
                            "en": OrderedDict({"the day before yesterday": "2 days ago",
                                               "yesterday": "yesterday",
                                               "today": "today",
                                               "the day after tomorrow": "in 2 days",
                                               "tomorrow": "tomorrow"}),
                            "fr": OrderedDict({"avant-hier": "il y a 2 jours",
                                                "hier": "hier",
                                                "aujourd'hui": "aujourd'hui",
                                                "après-demain": "dans 2 jours",
                                                "demain": "demain"})
                           }
        self.future_indicator =  {"it": {"tra"},
                                   "en": {"in"},
                                   "fr": {"dens"}}

        self.past_indicator = {"it": {"fa"},
                               "en": {"ago"},
                               "fr": {"il y a"}}

        self.date_indicator = {"it": {"giorni", "giorno"},
                               "en": {"day", "days"},
                               "fr": {"jour", "jours"}}

        self.time_indicator = {"it": {"ore", "minuti", "secondi", "ora", "minuto", "secondo"},
                               "en": {"hour", "hours", "minute", "minutes", "second", "seconds"},
                               "fr": {"heures", "heur", "minute", "minutes", "secondes", "seconde"}}

        self.day_time_separator = {"it": {"alle", "verso"},
                                   "en": {"at", "around"},
                                   "fr": {"à"}}  # tomorrow _at_ 3

        self.time_setters = {"it": {"mattina": lambda: self.morning,
                                    "a pranzo": lambda: self.lunch,
                                    "per pranzo": lambda: self.lunch,
                                    "pomeriggio": lambda: self.afternoon,
                                    "sera": lambda: self.evening,
                                    "per cena": lambda: self.evening,
                                    "a cena": lambda: self.evening,
                                    "notte": lambda: self.night,
                                    "adesso": lambda: Extractor.just_now(time_range=self.exact_time_timerange,
                                                                         timezone_str=self.timezone_str),
                                    "immediatamente": lambda: Extractor.just_now(time_range=self.exact_time_timerange,
                                                                                 timezone_str=self.timezone_str),
                                    "il prima possibile": lambda: Extractor.just_now(time_range=self.exact_time_timerange,
                                                                                     timezone_str=self.timezone_str),
                                    "subito": lambda: Extractor.just_now(time_range=self.exact_time_timerange,
                                                                         timezone_str=self.timezone_str)},
                             "en": {"morning": lambda: self.morning,
                                    "for lunch": lambda: self.lunch,
                                    "afternoon": lambda: self.afternoon,
                                    "evening": lambda: self.evening,
                                    "night": lambda: self.night,
                                    "as soon as possible": lambda: Extractor.just_now(time_range=self.exact_time_timerange,
                                                                                      timezone_str=self.timezone_str)},
                             "fr": {"matin": lambda: self.morning,
                                    "pour le déjeuner": lambda: self.lunch,
                                    "après-midi": lambda: self.afternoon,
                                    "soirée": lambda: self.evening,
                                    "nuit": lambda: self.night,
                                    "dès que possible": lambda: Extractor.just_now(time_range=self.exact_time_timerange,
                                                                                   timezone_str=self.timezone_str)}
                             }

        # If there is a number and am_pm, eg 8 di mattina
        self.am_pm = {"it": {"am": "AM", "pm": "PM",
                             "mattina": "AM", "pomeriggio": "PM", "sera": "PM",
                             "cena": "PM"},
                      "en": {"am": "AM", "morning": "AM", "pm": "PM", "afternoon": "PM"},
                      "fr": {"am": "AM", "pm": "PM", "matin": "AM",
                             "après-midi": "PM", "soir": "PM"}}

        # FIRST_NAME
        self.name_indicators = {"it": {"chiamo", "nome", "sono"},
                                "en": {"name"},
                                "fr": {"nom", "suis", "m'appelle", "appelle", "appareil"}
                                }

        logging.debug("Extractor instantiated.")

    def extract_entities(self, q: str,
                         language: Optional[str],
                         entity_types: Optional[Tuple] = None,
                         detect_language: bool = False) -> Optional[dict]:
        """
        * Set the language
        * Get all entities, filtered in case entities is not None

        :param q:
        :param language:
        :param entity_types:
        :param detect_language:
        :return:  # {"DATE": ["2014-05-11", "2020-11-01"], "FIRST_NAME": ["John"], "DETECTED_LANGUAGE": ["it"]}
        """
        result = dict()
        if detect_language:
            lan, conf = self.identifier.classify(q)
            if language is None:
                self.language = lan
                result = {"LANGUAGE": [self.language], "LANGUAGE_CHANGED": False}
            elif language != lan and conf > 0.95:
                self.language = lan
                result = {"LANGUAGE": [self.language], "LANGUAGE_CHANGED": True}
            else:
                self.language = language
                result = {"LANGUAGE": [self.language], "LANGUAGE_CHANGED": False}
        else:
            self.language = language

        if entity_types is None:
            entities_analyze = set(self.entity_func.keys())
        else:
            entities_analyze = set(self.entity_func.keys()).intersection(set(entity_types))

        if len(entities_analyze) == 0:
            return None

        for entity in list(entities_analyze):
            extraction = self.entity_func[entity](q)
            if extraction is not None:
                result.update(extraction)
        if len(result) > 0:
            return result
        else:
            return None

    def extract_first_name(self, q: str, language: Optional[str] = None) -> Optional[dict]:
        """

        :param q:
        :param language:
        :return: "John"
        """
        #TODO The file must have optional columns with each language pronunciation. For instance "Ludimilla" is pronunced "Lugimila", therefore will have it: Lugimila.
        logging.debug(f"extract_first_name: {q}, language: {language}")
        if language is None:
            language = self.language

        q = q.replace("'", " ")
        tokens = re.findall(r"\w+", q.lower(), re.UNICODE)
        token2index = dict((p, i) for i, p in enumerate(tokens))
        names = [w for w in tokens if w in self.first_names]
        result = None
        if len(tokens) < 5 and len(names) > 0:
            result = names[0]
        else:
            for indicator in self.name_indicators[language]:
                if token2index.get(indicator) is not None:
                    for name in names:
                        if abs(token2index.get(indicator) - token2index.get(name)) <= 2:
                            result = name.capitalize()
                            break

        if result is None:
            return None
        else:
            return {"FIRST_NAME": result.capitalize()}

    def _extract_day(self, q: str,
                     language: Optional[str] = None) -> Optional[arrow.arrow.Arrow]:
        """
        _extract_day("dopo domani", d=self.day_setters)

        :param q:
        :param d:
        :param language:

        """
        logging.debug("Called _extract_day")
        if language is None:
            language = self.language
        for s in self.day_setters[language].keys():
            if s in q.lower():
                return arrow.get(dateparser.parse(self.day_setters[language][language][s],
                                                  languages=[language],
                                                  settings={'RETURN_AS_TIMEZONE_AWARE': True})
                                 ).to(self.timezone_str)
        return None

    def _extract_time_range(self, q: str, d: dict,
                            language: Optional[str] = None) -> Optional[Tuple]:
        """
        _extract_time("dopo domani", d=self.day_setters)

        """
        if language is None:
            language = self.language
        for s in d[language].keys():
            if s in q.lower():
                return d[language][s]()
        return -1, -1, -1

    @staticmethod
    def just_now(time_range: int, timezone_str: str):
        now_ = arrow.now().to(timezone_str)
        return now_.datetime.hour, now_.datetime.minute, time_range

    @staticmethod
    def today(timezone_str: str):
        now_ = arrow.now().to(timezone_str)
        return now_.datetime.hour, now_.datetime.minute, 0

    def extract_time(self, q: str,
                     language: Optional[str] = None,
                     convert_night_hours_to_pm: bool = True) -> Optional[dict]:
        return self.extract_datetime(q=q,
                                     language=language,
                                     convert_night_hours_to_pm=convert_night_hours_to_pm,
                                     extract_date=False)

    def extract_datetime(self, q: str,
                         language: Optional[str] = None,
                         convert_night_hours_to_pm: bool = True,
                         extract_date: bool = True) -> Optional[dict]:
        """
        Extract a date, a time and assign a range of validity in minutes.

        E.g. (running the 19th of, May 2020)

        "oggi"                                  ->  2020-05-29 08:00, 16 hours
        "domani pomeriggio"                     ->  2020-05-20 15:00, 4 hours
        "dopodomani sera alle 7 e un quarto     ->  2020-05-21 19:15, 30 minutes

        :param q:
        :param language:
        :param convert_night_hours_to_pm: "domani alle 4" if 4 < self.day[0] then becomes 16
        :param extract_date: ***NB*** if true q as "1 e 30" won't be accepted. they could be date.
        :return:  {"DATE": YYYY-MM-DD", "TIME": HH:mm, "TIME_RANGE_MINUTES": int}
        """
        if language is None:
            language = self.language
        logging.debug(f"q prima: {q}")
        for k, v in self.time_string_replace[language].items():
            q = q.replace(k, v)
        logging.debug(f"q dopo: {q}")
        # Spacy tokenizer? It seems useless with speech2text anyway
        tokens = re.findall(r"\w+", q.lower(), re.UNICODE)
        # We could have {'t': [i1, i2], ...} because words could be repeated,
        # but we are dealing with short sentences
        token2index = dict((p, i) for i, p in enumerate(tokens))
        logging.debug(f"Tokens before tokens2numbers: {tokens}")
        tokens, n_indexes = tokens2numbers(tokens, language)
        logging.debug(f"Tokens after tokens2numbers: {tokens}")
        am_pm = ""
        for s in self.am_pm[language].keys():
            if s in tokens:
                logging.debug(f"TROVATO {s}")
                am_pm = self.am_pm[language][s]
                logging.debug(f"Settato am/pm a {am_pm}")
                break
        # Look for other indications ("alle 4", "pomeriggio"...)
        # There are numbers and there is a time separator ("alle", "at")
        time_separators = list(set(tokens).intersection(self.day_time_separator[language]))
        future_indicator_presence = len(set(tokens).intersection(self.future_indicator[language])) > 0
        past_indicator_presence = len(set(tokens).intersection(self.past_indicator[language])) > 0
        date_indicator_presence = len(set(tokens).intersection(self.date_indicator[language])) > 0
        time_indicator_presence = len(set(tokens).intersection(self.time_indicator[language])) > 0

        extracted_time = None
        time_range: Optional[float] = None
        numbers = []  # Numbers in the query

        # Let's see if there are "altroieri", "ieri" etc.
        # If so just set the day.
        extracted_day = self._extract_day(q=q, language=language)
        final_datetime: Optional[arrow.arrow] = None
        humanized_datetime: Optional[str] = None
        # if not look for weekday
        # "martedi prossimo" or "next tuesday" are not understood by parse
        if extracted_day is None:
            for wd in self.week_days[language]:
                wd_pos = token2index.get(wd)
                if wd_pos is not None:
                    for adv in self.past_adverb_list:
                        adv_pos = token2index.get(adv)
                        if adv_pos is not None:
                            if abs(adv_pos-wd_pos) == 1:
                                extracted_day = arrow.get(dateparser.parse(wd,
                                                                           languages=[language],
                                                                           settings={'RETURN_AS_TIMEZONE_AWARE': True}),
                                                          ).to(self.timezone_str)
                                break
                    if extracted_day is None:  # no past but there is a weekday: add a week
                        extracted_day = arrow.get(dateparser.parse(wd,
                                                                   languages=[language],
                                                                   settings={'RETURN_AS_TIMEZONE_AWARE': True}),
                                                  ).to(self.timezone_str).shift(days=7)
        # try with number + month
        if extracted_day is None:
            logging.debug("trying with number + month")
            for month in self.months[language]:
                month_pos = token2index.get(month)
                if month_pos is not None:
                    if len(n_indexes) > 0:
                        if abs(n_indexes[0] - month_pos) <= 2:
                            parsed_date = dateparser.parse(str(tokens[n_indexes[0]]) + " " + month,
                                                           languages=[language],
                                                           settings={'RETURN_AS_TIMEZONE_AWARE': True}),
                            if parsed_date[0] is not None:
                                extracted_day = arrow.get(parsed_date[0]).to(self.timezone_str)

        # parse does understand "in 1 day" but not "in 1 day at 5"
        if extracted_day is None \
                and date_indicator_presence:
            if len(time_separators) > 0:
                q_just_date = ' '.join([t for i, t in enumerate(tokens) if i < token2index[time_separators[0]]])
            else:
                q_just_date = ' '.join(tokens)
            logging.debug(f"q_just_date: {q_just_date}")
            extracted_day = arrow.get(dateparser.parse(q_just_date,
                                                       languages=[language],
                                                       settings={'RETURN_AS_TIMEZONE_AWARE': True}),
                                      ).to(self.timezone_str)

# If you want to set to today the date when not understood
#        extracted_day_guessed_today = False
#         if extracted_day is None and extract_date:
#             extracted_day = arrow.now()
#             extracted_day_guessed_today = True

        logging.debug(f"extracted_day: {extracted_day}")

        hour: int = -1
        minute: int = -1

        if extracted_time is None \
                and time_indicator_presence \
                and len(time_separators) == 0:  # "tomorrow at in 3 minutes", "domani verso 3 minuti fa" are not valid
            extracted_time = arrow.get(dateparser.parse(' '.join(tokens),
                                                        languages=[language],
                                                        settings={'RETURN_AS_TIMEZONE_AWARE': True}),
                                       ).to(self.timezone_str)
            time_range = self.exact_time_timerange

        logging.debug(f"Time separators: {time_separators}")
        logging.info(f"n_indexes: {n_indexes}, time_separators: {time_separators}, extract_date: {extract_date}")
        # There are numbers and time separators
        if extracted_time is None:
            if (len(n_indexes) > 0 and len(time_separators) > 0) or \
                    (not extract_date and len(n_indexes) > 0 and len(time_separators) == 0):
                #or...    (extracted_day_guessed_today and (len(n_indexes) > 0 and len(time_separators) == 0) or \
                for n in n_indexes:
                    if len(time_separators) > 0:
                        if n > token2index[time_separators[0]]:
                            numbers.append(int(tokens[n]))
                    else:
                        numbers.append(int(tokens[n]))
                if len(numbers) == 0:
                    # should not happen...
                    logging.warning("extract_datetime: Time separator but no numbers after")
                elif len(numbers) == 1:
                    logging.debug("extract_datetime: 1 number after separator.")
                    # "domani alle 3 (del pomeriggio)"
                    hour = numbers[0]
                    minute = 0
                    time_range = self.exact_time_timerange
                elif len(numbers) >= 2:
                    logging.debug("extract_datetime: >=2 number after separator.")
                    if len(numbers) >= 3:
                        logging.debug("extract_datetime: >=3 number after separator.")
                        # "at two thirty seven => 37"
                        if (token2index[numbers[1]] + 1 == token2index[numbers[2]] and
                                numbers[1] % 10 == 0 and 0 < numbers[2] < 10 and
                                20 < numbers[1] + numbers[2] < 60):
                            minute = numbers[1] + numbers[2]
                            hour = numbers[0]
                        # "at twenty two thirty
                        elif (token2index[numbers[0]] + 1 == token2index[numbers[1]] and
                                numbers[0] % 10 == 0 and 0 < numbers[1] < 10 and
                                20 < numbers[0] + numbers[1] < 25):
                            hour = numbers[0] + numbers[1]
                            minute = numbers[2]
                        time_range = self.exact_time_timerange
                    else:
                        hour = numbers[0]
                        minute = numbers[1]
                        time_range = self.exact_time_timerange
                    if language == 'it':
                        # "meno un quarto"
                        meno_pos = token2index.get("meno")
                        if meno_pos is not None:
                            if token2index[numbers[0]] < meno_pos < token2index[numbers[1]]:
                                hour = hour - 1
                                minute = 60 - minute
                logging.debug(f"AM/PM: '{am_pm}'")
                if not (0 <= hour <= 24 and 0 <= minute <= 60):
                    raise ValueError(f"hours or minutes out of range (no am/pm): {hour:02d}:{minute:02d}")
                if len(am_pm) == 0:
                    if convert_night_hours_to_pm and hour < self.day[0]:
                        logging.debug(f"Converting {hour}AM to PM")
                        hour = hour + 12
                else:
                    if 13 <= hour <= 24 and am_pm == 'PM':
                        am_pm = ''

                logging.debug(f"extracted_time: {hour:02d}:{minute:02d}{am_pm}")

                # Compute the time
                extracted_time = dateparser.parse(f"{hour:02d}:{minute:02d}{am_pm}",
                                                  settings={'RETURN_AS_TIMEZONE_AWARE': True,
                                                            'TIMEZONE': self.timezone_str})
                logging.debug(f"extracted_time:  {extracted_time}")
            else:  # No numbers or no time separator, e.g. "oggi pomeriggio alle... boh", "un tavolo per 7 domani", "domani"
                logging.info("extract_time: No time separator or No numbers")
                hour, minute, time_range = self._extract_time_range(q, self.time_setters)
                logging.debug(f"extracted_time: {hour:02d}:{minute:02d}{am_pm}")
                # Day was understood, eg "tomorrow". No time though.
                if hour == -1:  # and not extracted_day_guessed_today:
                    assert hour == minute
                    if extracted_day is not None and extracted_day.date() == arrow.now().date():  # today, then start from now, not from 8
                        hour, minute, time_range = self.today(timezone_str=self.timezone_str)
                        extracted_time = dateparser.parse(f"{hour:02d}:{minute:02d}",
                                                          settings={'RETURN_AS_TIMEZONE_AWARE': True,
                                                                    'TIMEZONE': self.timezone_str})
                    else:
                        hour, minute, time_range = self.day
                        extracted_time = dateparser.parse(f"{hour:02d}:{minute:02d}",
                                                          settings={'RETURN_AS_TIMEZONE_AWARE': True,
                                                                    'TIMEZONE': self.timezone_str})
                elif hour >= 0 and minute >= 0:  # hour and time are fine, don't care about guessing the day
                    extracted_time = dateparser.parse(f"{hour:02d}:{minute:02d}",
                                                      settings={'RETURN_AS_TIMEZONE_AWARE': True,
                                                                'TIMEZONE': self.timezone_str})
                    logging.debug(f"parsed extract_time: Time = {extracted_time}")

                # else:  # last hope. hour == -1 and extracted_day_guessed_today. Maybe it can be still par "tra 2 ore"
                #     assert hour == minute
                #     # use tokens because there is tokens2numbers
                #     extracted_time = dateparser.parse(" ".join(tokens),
                #                                       languages=[language],
                #                                       settings={'RETURN_AS_TIMEZONE_AWARE': True,
                #                                                 'TIMEZONE': self.timezone_str})
                #     time_range = self.exact_time_timerange
        if extracted_time is None:
            logging.info(f"extract_time: No time was guessed. Returning None.")
            return None
        if extracted_day is not None:
            final_datetime = extracted_day.replace(hour=extracted_time.hour,
                                                   minute=extracted_time.minute).to(self.timezone_str)
            humanized_datetime = humanize_arrow(date=final_datetime.to(self.timezone_str),
                                                language=self.language,
                                                round_to_minutes=self.round_to_minutes)
            logging.info(f"final time: {humanized_datetime}")

        logging.info(f"extracted time: f{extracted_time}")
        just_time = arrow.get(extracted_time).format("HH:mm")
        humanized_just_time = humanize_arrow(date=arrow.get(extracted_time).to(self.timezone_str),
                                             language=self.language,
                                             round_to_minutes=self.round_to_minutes,
                                             field='time')
        time_to = arrow.get(extracted_time).shift(minutes=time_range).replace(microsecond=0).to(self.timezone_str).format("HH:mm")
        if extracted_day is not None and final_datetime is not None and humanized_datetime is not None:
            humanized_just_date = humanize_arrow(date=final_datetime.to(self.timezone_str),
                                                 language=self.language,
                                                 round_to_minutes=self.round_to_minutes,
                                                 field='date')

            return {"DATETIME": final_datetime.replace(microsecond=0).isoformat(),
                    "JUST_DATE": final_datetime.format("YYYY-MM-DD"),
                    "JUST_TIME": just_time,
                    "TO_TIME": time_to,
                    "TIME_RANGE_MINUTES": str(time_range),
                    "HUMANIZED_DATETIME": humanized_datetime,
                    "HUMANIZED_JUST_TIME": humanized_just_time,
                    "HUMANIZED_JUST_DATE": humanized_just_date
                    }
        else:
            return {"JUST_TIME": just_time,
                    "TO_TIME": time_to,
                    "TIME_RANGE_MINUTES": str(time_range),
                    "HUMANIZED_JUST_TIME": humanized_just_time}
            



