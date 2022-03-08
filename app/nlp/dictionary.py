from locale import str

import arrow
from collections import OrderedDict
from typing import Optional, Tuple, List, Dict
import logging


class Dictionary:
    # def __init__(self):
    #     self.day = (9, 0, 0)  # from 9am, but time_range=0 bc we don't accept this time -too broad
    #     self.morning = (9, 0, 4*60)  # dalle 09:00 alle 13:00 (+4 ore)
    #     self.lunch = (12, 30, 2.5*60)
    #     self.afternoon = (15, 0, 4*60)
    #     self.evening = (19, 30, 4*60)
    #     self.night = (21, 0, 3*60)
    #     self.exact_time_timerange = 30  # "Alle 5 e mezza" => (17, 30, 30)

    # Set all attributes
    # for k, v in locals().items():
    #     if k == "self":
    #         continue
    #     self.__dict__[k] = v
    #     logging.debug("Session. Parameter {k}: {v}".format(k=k, v=self.__dict__[k]))

    def intent_integration_message(self):
        """
        What to say, and where to put it

        "Ha chiamato Anna {{INTENT_INTEGRATION_MESSAGE=}}"

        Where if "urgency" and "reschedule_appointment": "vuole modificare l'appuntamento il prima possibile"
        because urgency has position 1 and appointment_reschedule 0

        :return:
        """
        d = {
            "urgency": {"it": {0: ". Ha mostrato una certa urgenza", 1: "il prima possibile"}},
            "callback": {"it": {0: ". Ha chiesto di richiamare", 1: "e ha chiesto di richiamare"}},
            "pain": {"it": {0: ". Sembra che abbia dolore", 1: "e sembra aver dolore"}},
            "appointment_forgotten": {"it": {0: ". Sembra aver dimenticato l'orario dell'appuntamento", 1: "e sembra aver dimenticato l'orario dell'appuntamento"}},
            "appointment_create": {"it": {0: ". Vorrebbe avere un appuntamento", 1: "e ha chiesto se era possibile avere un appuntamento"}},
            "appointment_reschedule": {"it": {0: ". Vorrebbe cambiare l'orario del suo appuntamento", 1: "e vorrebbe cambiare l'orario del suo appuntamento"}},
            "ask_quotation": {"it": {0: ". Vorrebbe un preventivo", 1: "ed voleva un preventivo"}},
            "opening_time": {"it": {0: ". Voleva sapere gli orari di apertura, che ho comunicato", 1: "e voleva sapere gli orari di apertura, che ho comunicato"}},
            "your_name": {"it": {0: ". Ha chiesto il mio nome, che ho detto", 1: "e ha chiesto il mio nome, che ho comunicato"}},
            "reservation": {"it": {0: ". Voleva effettuare una prenotazione", 1: "e voleva effettuare una prenotazione"}},
            "how_are_you": {"it": {0: ". Sembra avermi chiesto come stavo", 1: "e mi ha chiesto, molto gentilmente, come stavo"}},
            "my_name": {"it": {0: ". Mi ha gentilmente comunicato il suo nome", 1: "e mi ha cortesemente comunicato il suo nome"}}
        }
        return d

    def intent_answer(self):
        """
        At the end of the conversation:

        "Thanks Anna {{INTENT_ANSWER=}}."

        Where if reschedule_appointment "la ricontattermo il prima possibile per spostare il suo appuntamento".

        :return:
        """
        d = {
            "urgency": {"it": {0: ". Cercheremo di fare il prima possibile", 1: "il prima possibile"}},
            "callback": {"it": {0: "la farò richiamare con piacere", 1: ", inoltre comunicherò che vuole essere richiamata"}},
            "pain": {"it": {0: "mi sembra di capire che Lei non stia bene, mi spiace", 1: ""}},
            "appointment_forgotten": {"it": {0: "vedremo di spostare il suo appuntamento", 1: ", ci attiveremo inoltre per cambiare l'orario del suo appuntamento"}},
            "appointment_create": {"it": {0: "vedremo di organizzare un appuntamento", 1: ", ci attiveremo inoltre per organizzare un appuntamento"}},
            "appointment_reschedule": {"it": {0: "cercheremo di cambiare l'orario del suo appuntamento", 1: ", ci attiveremo inoltre per cambiare l'orario del suo appuntamento"}},
            "ask_quotation": {"it": {0: "comunicherò la richiesta", 1: ",  la sua richiesta"}},
            "opening_time": {"it": {0: "", 1: ""}},
            "your_name": {"it": {0: "le posso dire che non mi chiamo né Siri né Alexa", 1: ""}},
            "reservation": {"it": {0: ". Voleva effettuare una prenotazione", 1: "e voleva effettuare una prenotazione"}},
            "how_are_you": {"it": {0: "per un'entità dotata di linguaggio ma non di pensiero direi che sto bene", 1: ""}},
            "my_name": {"it": {0: "spero di non aver sbagliato il suo nome, nel caso le chiedo di ripetermelo la prossima volta", 1: "e grazie per avermi comunicato il suo nome, se fosse errato le chiedo di ridirmelo la prossima volta"}}
        }
        return d

    def week_days(self, language: str):

        d = {"it": ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica",
                    "lunedi", "martedi", "mercoledi", "giovedi", "venerdi",
                    "lunedí", "martedí", "mercoledí", "giovedí", "venerdí"],
             "en": ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"],
             "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi" "dimanche"],
             "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
             }
        return d[language]

    def past_adverb_list(self, language: str):
        d = {"it": ["scorso", "passatp", "scorsa", "passata"],
             "en": ["past", "last", "ago"],
             "fr": ["dernière"],
             "es": ["pasado"]
             }
        return d[language]

    def this_week_adverb_list(self, language: str):
        d = {"it": ["prossimo", "questo"],
             "en": ["this"],
             "fr": ["prochain", "ce", "qui_vient"],
             "es": ["este", "que_viene"]
             }
        return d[language]

    def next_week_adverb_list(self, language: str):
        d = {"it": ["settimana_prossima"],
             "en": ["next", "next_week"],
             "fr": ["de_la_semaine_prochaine"],
             "es": ["próximo", "la_semana_que_viene", "semana_próxima"]
             }
        return d[language]

    def people_string_replace(self, language: str):

        d = {"it": {"quando persone":
                        "4 persone", "per occupazione": "4 persone", "una persona": "1 persone"},
             "en": {"other people": "4 people", "poor people": "4 people", "or people": "4 people", "before people": "4 people"},
             "fr": {},
             "es": {}
             }
        return d[language]

    def phrasal_expression_replace(self, language: str):
        """
        Various expressions should be taken together, like "sono con", or "mi puoi", "mi dici" should be taken as a single word.
        # TODO Dovrebbe essere casomai con regex, ogni volta che c'è una preposizione o pronome mi/ti etc si unisce. AL momento viene fatto guardando le frasi di training.
        # TODO O per lo meno certe parole (preposizioni, "non") vanno considerate solo nei bigrammi.
        :param language:
        :return:
        """

        d = {"it": {
                    " col ": "con ",
                    " colla ": "con ",
                    " coi ": " con ",
                    " della ": " di ",
                    " dei ": " di ",
                    " degli ": " di ",
                    " del ": " di ",
                    " al ": " a ",
                    "  sono con  ": "  sono_con  ",
                    " sono da  ": " sono_da ",
                    " sono a ": " sono_a ",
                    " sono verso ": " sono_verso ",
                    " sono di ": " sono_di ",
                    " sono in ": " sono_in ",
                    " sono su ": " sono_su ",
                    " sono la dottoressa ": " sono_la_dottoressa ",
                    " sono il dottor ": " sono_il_dottor ",
                    " sono la signora ": " sono_la_signora ",
                    " sono il signor ": " sono_il_signor ",
                    " mi sono ": " mi_sono ",
                    " mi puoi ": " mi_puoi ",
                    " mi dai ": " mi_dai ",
                    " mi dite ": " mi_dite ",
                    " mi fai ": " mi_fai ",
                    " mi potete ": " mi_potete ",
                    " mi ricontatta ": " mi_ricontatta ",
                    " mi ricontattate ": " mi_ricontattate ",
                    " mi contattate ": " mi_contattate ",
                    " mi fa ": " mi_fa ",
                    " mi da ": " mi_da ",
                    " mi richiami ": " mi_richiami ",
                    " Mi chiami ": " Mi_chiami ",
                    " mi richiamate ": " mi_richiamate ",
                    " mi ricontatti ": " mi_ricontatti ",
                    " mi può ": " mi_può ",
                    " parlare con ": " parlare_con ",
                    " parlare col ": " parlare_col ",
                    " mi vuole ": " mi_vuole ",
                    " mi chiamate ": " mi_chiamate ",
                    " mi chiama ": " mi_chiama ",
                    " mi chiamo ": " mi_chiamo ",
                    " mio nome è ": " mio_nome_è ",
                    " mio nome é ": " mio_nome_è ",
                    " ci aggiorniamo ": " ci_aggiorniamo ",
                    " mio numero ": " mio_numero ",
                    " due chiacchiere con ": " due_chiacchiere_con ",
                    " mi volete ": " mi_volete ",
                    " non mi avete ": " non_mi_avete ",
                    " non mi chiamo ": " non_mi_chiamo ",
                    " non mi_chiamo ": " non_mi_chiamo ",
                    " non_mi chiamo ": " non_mi_chiamo ",
                    " non avete ": " non_avete ",
                    " ditemi voi ": " ditemi_voi ",
                    " ti devo ": " ti_devo ",
                    " mi scriva ": " mi_scriva ",
                    " mi scrive ": " mi_scrive ",
                    " non mi ricordo ": " non_mi_ricordo ",
                    " non_mi ricordo ": " non_mi_ricordo ",
                    " non mi_ricordo ": " non_mi_ricordo ",
                    " mi ricordo ": " mi_ricordo ",
                    " non mi ricordavo ": " non_mi_ricordavo ",
                    " non ricordo ": " non_ricordo ",
                    " non so ": " non_so ",
                    " non sono ": " non_sono ",
                    " non posso ": " non_posso ",
                    " non voglio ": " non_voglio ",
                    " non possiamo ": " non_possiamo ",
                    " rinviare a ": " rinviare_a ",
                    " non riesco ": " non_riesco"
                    },
             "en": {"this is": "this_is"},
             "fr": {"au téléphone": "au_téléphone", "à l appareil": "à_l_appareil", "m appelle": "m_appelle", "c est": "c_est"},
             "es": {}
             }
        return d[language]

    def time_string_replace(self, language: str):

        d = {"it": OrderedDict({"settimana prossima": "settimana_prossima",
                                "domattina": "domani mattina",
                                "stasera": "oggi sera",
                                "questa sera": "oggi sera",
                                "stamattina": "oggi mattina",
                                "mezzora": "30 minuti",
                                "mezz'ora": "30 minuti",
                                "un'oretta": "1 ora", "un'ora": "1 ora",
                                "un oretta": "1 ora", "un ora": "1 ora",
                                "un giorno": "1 giorno", "una decina di": "10",
                                "una dozzina di": "12", "mezza dozzina": "6",
                                "una ventina di": "20", "una trentina di": "30",
                                "una quarantina di": "40", "una manciata di": "15",
                                "una settimana": "1 settimana", "un minuto": "1 minuto",
                                "e un quarto": "e 15", "e 1 quarto": "e 15",
                                "meno un quarto": "meno 15",
                                "e mezza": "e 30", "e mezzo": "e 30",
                                "e tre quarti": "e 45",
                                "e 3 quarti": "e 45", "questora": "adesso",
                                "all'una": "alle 1",
                                "a mezzanotte": "alle ore 23 e 59",
                                "a mezza notte": "alle ore 23 e 59",
                                "a mezzogiorno": "alle ore 12 00 PM",
                                "a mezzo giorno": "alle ore 12 00 PM",
                                "vigilia di natale": "24 dicembre",
                                "natale": "25 dicembre",
                                "santo stefano": "26 dicembre",
                                "capodanno": "31 dicembre"}),
             "en": OrderedDict({
                                "and a half": "30",
                                "a.m.": "AM",
                                'twenty first': '21',
                                'twenty 1st': '21',
                                '21st': '21',
                                'twenty second': '22',
                                'twenty 2nd': '22',
                                '22nd': '22',
                                'thirty first': '31',
                                'thirty 1st': '31',
                                '31st': '31',
                                "xmas": "christmas",
                                "christmas eve": "24 december",
                                "christmas": "25 december",
                                "saint stephen": "26 december",
                                "new years eve": "31 december",
                                "new years": "31 december",
                                "new year's eve": "31 december",
                                "new year's": "31 december"
             }),
             "fr": OrderedDict({"de la semaine prochaine": "de_la_semaine_prochaine",
                                "minuit": "à 23:59",
                                "veille de noël": "24 décembre",
                                "réveillon de noël": "24 décembre",
                                "veille de noel": "24 décembre",
                                "réveillon de noel": "24 décembre",
                                "noel": "25 décembre",
                                "noël": "25 décembre",
                                "saint stephen": "26 décembre",
                                "nouvel an": "31 décembre"
                                }),
             "es": OrderedDict({"la semana que viene": "la_semana_que_viene",
                                "que viene": "que_viene",
                                "semana próxima": "semana_próxima",
                                "de la mañana": "de_la_mañana",
                                "por la mañana": "por_la_mañana",
                                "por la noche": "por_la_noche",
                                "a media noche": "a las 23:59",
                                "a las": "a_las",
                                "a la": "a_la",
                                "alrededor de": "alrededor_de",
                                "menos cuarto": "menos 15",
                                "y cuarto": "y 15",
                                "y media": "y 30",
                                "esta noche": "hoy por la noche",
                                "a la tarde": "por la tarde",
                                "esta tarde": "hoy por la tarde",
                                "nochebuena": "24 diciembre",
                                "noche buena": "24 diciembre",
                                "navidad": "25 diciembre",
                                "año nuevo": "31 diciembre"
                                })
             }
        return d[language]

    def months(self, language: str):
        d = {"it": ["gennaio", "febbraio",
                    "marzo", "aprile", "maggio", "giugno",
                    "luglio", "agosto", "settembre",
                    "ottobre", "novembre", "dicembre"],
             "en": ["january", "february", "march",
                    "april", "may", "june", "august",
                    "september", "october", "november", "december"],
             "fr": ["janvier", "février", "mars",
                    "avril", "mai", "juin", "août",
                    "septembre", "octobre", "novembre", "décembre"],
             "es": ["enero", "febrero", "marzo",
                    "abril", "mayo", "junio", "agosto",
                    "septiembre", "octubre", "noviembre", "diciembre"]}
        return d[language]

    def day_setters_substitute(self, language: str):
        d = {"it": OrderedDict({"altroieri": "2 giorni fa", "altro ieri": "2 giorni fa", "l'altro ieri": "2 giorni fa",
                                "ieri": "ieri", "oggi": "oggi",
                                "dopo domani": "tra 2 giorni", "dopodomani": "tra 2 giorni",
                                "domani": "domani", "domattina": "domani mattina"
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
                                "demain": "demain"}),
             "es": OrderedDict({"anteayer": "hace 2 días",
                                "ayer": "ayer",
                                "hoy": "hoy",
                                "pasado mañana": "en 2 días",
                                "mañana": "mañana"})
             }

        return d[language]

    def time_setters_substitute(self, language: str):
        d = {"it": OrderedDict({"tra poco": "tra 10 minuti",
                                "il prima possibile": "tra 5 minuti"
                                }),
             "en": OrderedDict({"as soon as possible": "in 5 minutes"
                                }),
             "fr": OrderedDict({"dès que possible": "dans 5 minutes",
                                "maintenant": "dans 5 minutes"
                                }),
             "es": OrderedDict({"ahora": "en 5 minutos",
                                "tan pronto como sea posible": "en 5 minutos"
                                })
             }

        return d[language]

    def future_indicator(self, language: str):
        d = {"it": {"tra"},
             "en": {"in"},
             "fr": {"dens"},
             "es": {"en"}}

        return d[language]

    def past_indicator(self, language: str):
        d = {"it": {"fa"},
             "en": {"ago"},
             "fr": {"il y a"},
             "es": {"hace"}
             }

        return d[language]

    def date_indicator(self, language: str):
        d = {"it": {"giorni", "giorno"},
             "en": {"day", "days"},
             "fr": {"jour", "jours"},
             "es": {"día", "días"}}

        return d[language]

    def time_indicator(self, language: str):
        d = {"it": {"ore", "minuti", "secondi", "ora", "minuto", "secondo"},
             "en": {"hour", "hours", "minute", "minutes", "second", "seconds"},
             "fr": {"heures", "heur", "minute", "minutes", "secondes", "seconde"},
             "es": {"hora", "horas", "minuto", "minutos", "segundo", "segundos"}}

        return d[language]

    #TODO
    def preposition(self, language: str):
        d = {"it": {"di", "a", "da", "in", "con", "su", "per", "tra", "fra"},
             "en": {"for", "from"},
             "fr": {"dw"},
             "es": {"de"}
             }

        return d[language]

    def day_time_separator(self, language: str):
        """
        If composed by more than 1 word (eg Spanish "a las"), it must be
        If composed by more than 1 word (eg Spanish "a las"), it must be
        put as "a-las" and "a las": "a-las" added time_string_replace.
        :param language:
        :return:
        """
        d = {"it": {"alle", "verso"},
             "en": {"at", "around"},
             "fr": {"à"},
             "es": {"a_las", "a_la", "alrededor_de"}}  # tomorrow _at_ 3, 1

        return d[language]

    def time_setters(self, language: str,
                     morning: Tuple,
                     lunch: Tuple,
                     afternoon: Tuple,
                     evening: Tuple,
                     night: Tuple,
                     exact_time_timerange: int,
                     timezone_str: str
                     ):

        d = {"it": {"mattino": lambda: morning,
                    "mattina": lambda: morning,
                    "a pranzo": lambda: lunch,
                    "per pranzo": lambda: lunch,
                    "pomeriggio": lambda: afternoon,
                    "sera": lambda: evening,
                    "per cena": lambda: evening,
                    "a cena": lambda: evening,
                    "notte": lambda: night,
                    # This is normally understood by dateparser (or substituted in time_setter_substitute
                    "adesso": lambda: Dictionary.just_now(time_range=exact_time_timerange,
                                                          timezone_str=timezone_str),
                    "immediatamente": lambda: Dictionary.just_now(time_range=exact_time_timerange,
                                                                  timezone_str=timezone_str),
                    "il prima possibile": lambda: Dictionary.just_now(time_range=exact_time_timerange,
                                                                      timezone_str=timezone_str),
                    "subito": lambda: Dictionary.just_now(time_range=exact_time_timerange,
                                                          timezone_str=timezone_str),
                    "ora": lambda: Dictionary.just_now(time_range=exact_time_timerange,
                                                       timezone_str=timezone_str)
                    },
             "en": {"morning": lambda: morning,
                    "for lunch": lambda: lunch,
                    "afternoon": lambda: afternoon,
                    "evening": lambda: evening,
                    "night": lambda: night,
                    # This is normally understood by dateparser, but creates problems there
                    "as soon as possible": lambda: Dictionary.just_now(time_range=exact_time_timerange,
                                                                       timezone_str=timezone_str),
                    "now": lambda: Dictionary.just_now(time_range=exact_time_timerange,
                                                       timezone_str=timezone_str),
                    "immediately": lambda: Dictionary.just_now(time_range=exact_time_timerange,
                                                               timezone_str=timezone_str),
                    "asap": lambda: Dictionary.just_now(time_range=exact_time_timerange,
                                                               timezone_str=timezone_str)
                    },
             "fr": {"matin": lambda: morning,
                    "pour le déjeuner": lambda: lunch,
                    "après-midi": lambda: afternoon,
                    "soirée": lambda: evening,
                    "nuit": lambda: night,
                    # This is normally understood by dateparser, but creates problems there
                    "dès que possible": lambda: Dictionary.just_now(time_range=exact_time_timerange,
                                                                    timezone_str=timezone_str),
                    "maintenant": lambda: Dictionary.just_now(time_range=exact_time_timerange,
                                                              timezone_str=timezone_str)

                    },
             "es": {"por la mañana": lambda: morning,
                    "para el almuerzo": lambda: lunch,
                    "para cenar": lambda: night,
                    "por la tarde": lambda: evening,
                    "por la noche": lambda: night,
                    # This is normally understood by dateparser, but creates problems there
                    "lo antes posible": lambda: Dictionary.just_now(time_range=exact_time_timerange,
                                                                    timezone_str=timezone_str),
                    "ahora mismo": lambda: Dictionary.just_now(time_range=exact_time_timerange,
                                                               timezone_str=timezone_str)
                    }
             }

        return d[language]

        # If there is a number and am_pm, eg 8 di mattina
    def am_pm(self, language: str):
        d = {"it": {"am": "AM", "pm": "PM",
                    "mattina": "AM", "pomeriggio": "PM", "sera": "PM",
                    "stasera": "PM","cena": "PM"},
             "en": {"am": "AM", "morning": "AM", "pm": "PM", "afternoon": "PM"},
             "fr": {"am": "AM", "pm": "PM", "matin": "AM",
                    "après-midi": "PM", "soir": "PM"},
             "es": {"am": "AM", "por_la_mañana": "AM", "de_la_mañana": "AM", "por_la_tarde": "PM", "tarde": "PM", "noche": "PM"}
             }

        return d[language]

    # FIRST_NAME
    def first_name_indicators(self, language: str) -> Dict:
        """
        Eg: "This is Alemi Mario" => this_is can have a number +2 index later
        :param language:
        :return:
        """
        d = {"it": {"mi_chiamo": 2, "mio_nome_è": 2, "sono": 2, "sono_la_dottoressa": 2, "sono_il_dottor": 2, "sono_la_signora": 2, "sono_il_signor": 2},
             "en": {"name": 3, "speaking": -2, "this_is": 1},
             "fr": {"c_est": 2, "nom": 2, "au_téléphone": -2, "suis": 1, "m_appelle": 1, "mappelle": 1, "appelle": 1, "à_l_appareil": -1},
             "es": {"llamo": 2, "nombre": 2, "soy": 1, "habla": 1}
             }

        return d[language]

    def for_n_people_indicators(self, language: str):
        d = {"it": "per",
             "en": "for",
             "fr": "pour",
             "es": "por"
             }

        return d[language]

    def excluded_words(self, language: str):
        d = {"it": {"l", "il", "lo", "la", "i", "gli", "le", "un", "uno", "una", "buongiorno", "buonasera", "grazie"},
             "en": {"a", "the", "certain"},
             "fr": {"le", "un", "une"},
             "es": {"el", "la", "un"}
             }
        return d[language]

    def intent_ngrams(self, language: str):
        d = {"it": {
            "urgency": {1: ["urgenza", "urgente"],
                        2: ["assolutamente_bisogno", "con_urgenza", "prima_possibile"],
                        3: ["prima_possibile"]
                        },
            "callback": {1: ["urgenza", "urgente"],
                         2: ["assolutamente_bisogno", "con_urgenza", "prima_possibile"],
                         3: ["il_prima_possibile"]
                         },
            "pain": {1: ["dolore", "male"],
                     2: ["fa_male", "ho_dolore"],
                     3: [""]
                     },
            "appointment_create": {1: ["urgenza", "urgente"],
                                   2: ["assolutamente_bisogno", "con_urgenza", "prima_possibile"],
                                   3: ["il_prima_possibile"]
                                   },
            "appointment_cancel": {1: ["cancellare", "appuntamento"],
                                   2: ["assolutamente_bisogno", "con_urgenza", "prima_possibile"],
                                   3: ["il_prima_possibile"]
                                   },
            "appointment_postpone": {1: ["rimandare", "appuntamento"],
                                     2: ["assolutamente_bisogno", "con_urgenza", "prima_possibile"],
                                     3: ["il_prima_possibile"]
                                     },

            "quotation": {1: ["preventivo", "urgente"],
                          2: ["vorrei_preventivo", "con_urgenza", "prima_possibile"],
                          3: ["il_prima_possibile"]
                          },
            "trouble": {1: ["problema", "urgente"],
                        2: ["assolutamente_bisogno", "con_urgenza", "prima_possibile"],
                        3: ["il_prima_possibile"]
                        }
        },
        }
        return d[language]

    @staticmethod
    def just_now(time_range: int, timezone_str: str):
        now_ = arrow.now().to(timezone_str)
        return now_.datetime.hour, now_.datetime.minute, time_range

    @staticmethod
    def today(timezone_str: str):
        now_ = arrow.now().to(timezone_str)
        return now_.datetime.hour, now_.datetime.minute, 0

