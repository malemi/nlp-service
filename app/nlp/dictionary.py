from locale import str

import arrow
from collections import OrderedDict
from typing import Optional, Tuple, List, Dict


class Dictionary:

    def intent_integration_message(self):
        """
        What to say, and where to put it

        "Ha chiamato Anna {{INTENT_INTEGRATION_MESSAGE=}}"

        Where if "urgency" and "reschedule_appointment": "vuole modificare l'appuntamento il prima possibile"
        because urgency has position 1 and appointment_reschedule 0

        :return:
        """
        d = {
            "info_request": {"it": {0: "sembra avere bisogno di informazioni", 1: ", inoltre sembra avere bisogno di informazioni"}},
            "talk_to_someone": {"it": {0: "voleva probabilmente parlare con qualcuno che non fossi io", 1: ", inoltre sembrava aver bisogno parlare con qualcuno che non fossi io"}},
            "urgency": {"it": {0: "", 1: "il prima possibile"}},
            "callback": {"it": {0: "mi ha chiesto se puoi richiamare", 1: "e ha chiesto di richiamare"}},
            "pain": {"it": {0: "ha chiamato, e credo sia importante richiamare", 1: "e sembra aver dolore"}},
            "appointment_forgotten": {"it": {0: "ti ha chiamato per sapere l'orario dell'appuntamento", 1: ", inoltre sembra aver dimenticato l'orario dell'appuntamento"}},
            "appointment_create": {"it": {0: "mi ha detto che vorrebbe un appuntamento", 1: ", inoltre mi ha chiesto se era possibile avere un appuntamento"}},
            "appointment_reschedule": {"it": {0: "mi ha chiesto se è possibile cambiare l'orario del suo appuntamento", 1: ", inoltre vorrebbe cambiare l'orario del suo appuntamento"}},
            "ask_quotation": {"it": {0: "ti ha chiamato e, se ho ben capito, vorrebbe un preventivo", 1: ", inoltre, se ho ben capito, voleva un preventivo"}},
            "opening_time": {"it": {0: "ha chiamato per sapere gli orari di apertura", 1: ", inoltre mi ha chiesto quali sono gli orari di apertura"}},
            "your_name": {"it": {0: "ha chiamato e mi ha chiesto come mi chiamo (!)", 1: ", inoltre credo abbia chiesto il mio nome"}},
            "reservation": {"it": {0: "mi ha chiesto se poteva effettuare una prenotazione", 1: ", inoltre voleva effettuare una prenotazione"}},
            "takeaway": {"it": {0: "mi ha chiesto informazioni sull'asporto", 1: ", inoltre ha chiesto informazioni sull'asporto"}},
            "how_are_you": {"it": {0: "", 1: ""}},
            "name_understood": {"it": {0: "mi ha gentilmente comunicato il suo nome, che spero aver capito bene", 1: ", inoltre mi ha comunicato il suo nome, spero di averlo capito bene"}},
            "name_not_understood": {"it": {0: "mi ha gentilmente comunicato il suo nome, che non ho capito", 1: ", inoltre mi ha comunicato il suo nome, che però non ho capito"}}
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
            "info_request": {"it": {0: "cercheremo di farle sapere quanto prima, ", 1: "e cercheremo di farle sapere quanto prima."}},
            "talk_to_someone": {"it": {0: ", riferirò la sua richiesta a chi di dovere, ", 1: "inoltre riferirò la sua richiesta."}},
            "urgency": {"it": {0: ", cercheremo di fare il prima possibile, ", 1: "il prima possibile."}},
            "callback": {"it": {0: ", riferirò che vuol essere richiamata, ", 1: "inoltre comunicherò che vuole essere richiamata. "}},
            "pain": {"it": {0: ", riferirò del problema, ", 1: " inoltre riferirò del problema."}},
            "appointment_forgotten": {"it": {0: ", vedremo di spostare il suo appuntamento, ", 1: "inoltre ci attiveremo per cambiare l'orario del suo appuntamento."}},
            "appointment_create": {"it": {0: ", vedremo di organizzare un appuntamento, ", 1: " inoltre ci attiveremo per organizzare un appuntamento."}},
            "appointment_reschedule": {"it": {0: ", cercheremo di cambiare l'orario del suo appuntamento, ", 1: " inoltre ci attiveremo per cambiare l'orario del suo appuntamento."}},
            "ask_quotation": {"it": {0: ", comunicherò la richiesta, ", 1: " inoltre comunicherò immediatamente la sua richiesta."}},
            "opening_time": {"it": {0: "", 1: ""}},
            "your_name": {"it": {0: ", se ho ben capito ha chiesto il mio nome, giusto? posso dirle che non mi chiamo né Siri né Alexa.", 1: " Mi sembra anche che mi abbia chiesto come mi chiamo, che dirle? Siri o Alexa credo siano troppo banali... scelga lei! "}},
            "reservation": {"it": {0: ", la farò ricontattare per la sua prenotazione, ", 1: " inoltre la farò ricontattare per la prenotazione."}},
            "takeaway": {"it": {0: ", la farò ricontattare per l'asporto, ", 1: " inoltre la farò ricontattare per l'asporto."}},
            "how_are_you": {"it": {0: ", mi sembra mi abbia chiesto come sto, o sbaglio? Comunque, devo dirle che, come tutte le entità dotate di linguaggio ma non di pensiero, posso dire di star bene.", 1: " Un ultima cosa, so ho capito bene, mi sembra che lei mi abbia chiesto come sto. Non saprei come risponderle, perché non ho autocoscienza né pensiero. Posso che dirle che sono felice, ecco."}},
            "name_understood": {"it": {0: ", spero di non aver sbagliato il suo nome, nel caso la prossima volta me lo ridica dicendo, mi chiamo, e poi il nome corretto, " , 1: " e grazie per avermi comunicato il suo nome, se fosse errato la prossima volta me lo ridica dicendo, mi chiamo, e poi il nome corretto"}}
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

    def past_adverb_indicator(self, language: str):
        d = {"it": {"scorso", "passatp", "scorsa", "passata"},
             "en": {"past", "last", "ago"},
             "fr": {"dernière"},
             "es": {"pasado"}
             }
        return d[language]

    def this_week_indicator(self, language: str):
        d = {"it": {"prossimo", "questo"},
             "en": {"this"},
             "fr": {"prochain", "ce", "qui_vient"},
             "es": {"este", "que_viene"}
             }
        return d[language]

    def next_week_indicator(self, language: str):
        d = {"it": {"settimana_prossima"},
             "en": {"next", "next_week"},
             "fr": {"de_la_semaine_prochaine"},
             "es": {"próximo", "la_semana_que_viene", "semana_próxima"}
             }
        return d[language]

    def people_string_replace(self, language: str):

        d = {"it": {"quando persone":
                        "4 persone", "per occupazione": "4 persone", "una persona": "1 persone", "siamo in": "siamo_in", "per le": "per_le", "per la": "per_le"},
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
                    "1 prenotazione": "prenotazione",
                    "disdetta ": "disdire ",
                    " siamo in": " siamo_in ",
                    " grazie mille ": " grazie ",
                    " nel ": " in ",
                    " col ": "con ",
                    " colla ": "con ",
                    " coi ": " con ",
                    " della ": " di ",
                    " dello ": " di ",
                    " dei ": " di ",
                    " degli ": " di ",
                    " del ": " di ",
                    " al ": " a ",
                    " allo ": " a ",
                    " alle ": " a ",
                    " agli ": " a ",
                    " dal ": " da ",
                    " sono con ": " sono_con ",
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
                    " parlare col ": " parlare_con ",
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

        d = {"it": OrderedDict({"una prenotazione": "prenotazione",
                                "una persona": "persona",
                                "settimana prossima": "settimana_prossima",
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
                                "capodanno": "31 dicembre",
                                "il prima possibile": "adesso",
                                "tra poco": "tra 5 minuti"}),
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
                                "new year's": "31 december",
                                "as soon as possible": "now"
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
             "es": OrderedDict({
                                "la semana que viene": "la_semana_que_viene",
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
        """
        NB LEAVE REPETITIONS LIKE "tomorrow": "tomorrow" there. The analysis is done only if keys are found.
        :param language:
        :return:
        """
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

    def day_indicator(self, language: str):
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
                    "prima possibile": lambda: Dictionary.just_now(time_range=exact_time_timerange,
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
        Eg: "This is Alemi Mario" => this_is can have a name +2 index later
        :param language:
        :return:
        """
        d = {"it": {"mi_chiamo": 2, "mio_nome_è": 2, "sono": 2, "sono_la_dottoressa": 2, "sono_il_dottor": 2, "sono_la_signora": 2, "sono_il_signor": 2},
             "en": {"name": 3, "speaking": -2, "this_is": 2},
             "fr": {"c_est": 2, "nom": 2, "au_téléphone": -2, "suis": 1, "m_appelle": 1, "mappelle": 1, "appelle": 1, "à_l_appareil": -1},
             "es": {"llamo": 2, "nombre": 2, "soy": 1, "habla": 1}
             }
        return d[language]

    def people_indicators(self, language: str):
        d = {
            "it": {"tavolo_per": 1, "per": 1, "siamo_in": 1, "persone": -1, "persona": -1},
            "en": {"table_for": 1, "for": 1, "we_are": 1, "people": -1, "person": -1},
            "fr": {"table_pour": 1, "pour": 1, "personnes": -1, "personne": -1},
            "es": {"para": 1, "personas": -1, "persona": -1}
        }
        return d[language]

    def greetings_answers(self, language: str):
        d = {
            "it": {
                "ciao_assistente": "grazie per il saluto, ciao anche a lei",
                "grazie_assistente": "grazie a lei per la cortesia",
                "buona_pasqua": "buona pasqua anche a lei",
                "la_ringrazio": "grazie a lei",
                "ti_ringrazio": "grazie a lei",
                "grazie_mille": "grazie a lei per aver chiamato",
                "grazie":  "grazie a lei",
                "ci sentiamo": "a presto allora",
                "ci sentiremo": "a risentirci allora",
                "ci aggiorniamo": "a presto",
                "arrivederci": "arrivederci anche a lei",
                "arrivederla": "arrivederla a presto",
                "alla_prossima": "alla prossima allora",
                "a_prossima": "alla prossima allora",
                "a_presto": "certo, speriamo a presto",
                "ciao": "un caro saluto",
                "buongiorno": "buongiorno anche a lei",
                "buon_appetito": "riferirò, con la precauzione che lappetito vien mangiando",
                "buona_cena": "buon appetito anche a lei",
                "buon_pranzo": "un augurio di un buon pranzo anche a lei",
                "buona_giornata": "buona giornata anche a lei",
                "buona_serata": "buona serata anche a lei",
                "buonanotte": "buona notte anche a lei",
                "bacio": "riferirò con piacere",
                "bacione": "riferirò con piacere",
                "abbraccio": "riferirò con piacere",
                "a_più_tardi": "a più tardi allora",
                "a domani": "a domani allora"
            },
            "en": {
                "goodnight": "goodnight to you too"
            }
        }
        return d[language]

    def excluded_words(self, language: str):
        d = {"it": {"l", "il", "lo", "la", "i", "gli", "le", "un", "uno", "una", "buongiorno", "buonasera", "grazie"},
             "en": {"a", "the", "certain"},
             "fr": {"le", "un", "une"},
             "es": {"el", "la", "un"}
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

