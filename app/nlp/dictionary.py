from locale import str

import arrow
from collections import OrderedDict
from typing import Optional, Tuple, List, Dict


class Dictionary:
    def week_days(self, language: str):
        d = {"it": ["lunedì", "martedì", "mercoledì", "giovedì", "venerdì", "sabato", "domenica",
                    "lunedi", "martedi", "mercoledi", "giovedi", "venerdi",
                    "lunedí", "martedí", "mercoledí", "giovedí", "venerdí"],
             "en": ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"],
             "fr": ["lundi", "mardi", "mercredi", "jeudi", "vendredi", "samedi" "dimanche"],
             "es": ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"],
             "pt": ["segunda-feira", "terça-feira", "quarta-feira", "quinta-feira", "sexta-feira", "sábado", "domingo"],
             "de": ["Montag", "Dienstag", "Mittwoch", "Donnerstag", "Freitag", "Samstag", "Sonntag"]
             }
        return d[language]

    def past_adverb_indicator(self, language: str):
        d = {"it": {"scorso", "passatp", "scorsa", "passata"},
             "en": {"past", "last", "ago"},
             "fr": {"dernière"},
             "es": {"pasado", "pasada"},
             "pt": {"passado", "passada"},
             "de": {"letztes"}
             }
        return d[language]

    def this_week_indicator(self, language: str):
        d = {"it": {"prossimo", "questo"},
             "en": {"this"},
             "fr": {"prochain", "ce", "qui_vient"},
             "es": {"este", "que_viene"},
             "pt": {"este", "esta"},
             "de": {"diese", "dieses"}
             }
        return d[language]

    def next_week_indicator(self, language: str):
        d = {"it": {"settimana_prossima"},
             "en": {"next", "next_week"},
             "fr": {"de_la_semaine_prochaine"},
             "es": {"próximo", "la_semana_que_viene", "semana_próxima"},
             "pt": {"próximo", "próxima_semana"},
             "de": {"nächste"}
             }
        return d[language]

    def people_string_replace(self, language: str):

        d = {"it": {"quando persone":
                        "4 persone", "per occupazione": "4 persone", "una persona": "1 persone", "siamo in": "siamo_in", "per le": "per_le", "per la": "per_le"},
             "en": {"other people": "4 people", "poor people": "4 people", "or people": "4 people", "before people": "4 people"},
             "fr": {},
             "es": {},
             "pt": {},
             "de": {}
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
            "es": {},
            "pt": {},
            "de": {}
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
             }),
             "pt": OrderedDict(
                 {
                     "uma reserva": "reserva",
                     "uma pessoa": "pessoa",
                     "próxima semana": "semana_proxima",
                     "amanhã de manhã": "amanhã de manhã",
                     "esta noite": "hoje à noite",
                     "esta manhã": "hoje de manhã",
                     "meia hora": "30 minutos",
                     "uma horinha": "1 hora", "uma hora": "1 hora",
                     "um dia": "1 dia", "cerca de dez": "10",
                     "uma dúzia de": "12", "meia dúzia": "6",
                     "cerca de vinte": "20", "cerca de trinta": "30",
                     "cerca de quarenta": "40", "um punhado de": "15",
                     "uma semana": "1 semana", "um minuto": "1 minuto",
                     "e um quarto": "e 15",
                     "menos um quarto": "menos 15",
                     "e meia": "e 30", "e meio": "e 30",
                     "e três quartos": "e 45", "agora mesmo": "agora",
                     "à uma": "às 1",
                     "à meia-noite": "às 23h59",
                     "ao meio-dia": "às 12h00 PM",
                     "véspera de Natal": "24 de dezembro",
                     "Natal": "25 de dezembro",
                     "Santo Estêvão": "26 de dezembro",
                     "Ano Novo": "31 de dezembro",
                     "o mais rápido possível": "agora",
                     "em breve": "em 5 minutos"
                 }),
             "de": OrderedDict({
                 "eine Reservierung": "Reservierung",
                 "eine Person": "Person",
                 "nächste Woche": "nächste_Woche",
                 "morgen früh": "morgen früh",
                 "heute Abend": "heute Abend",
                 "heute Morgen": "heute Morgen",
                 "eine halbe Stunde": "30 Minuten",
                 "etwa eine Stunde": "1 Stunde", "eine Stunde": "1 Stunde",
                 "ein Tag": "1 Tag", "etwa zehn": "10",
                 "etwa ein Dutzend": "12", "ein halbes Dutzend": "6",
                 "etwa zwanzig": "20", "etwa dreißig": "30",
                 "etwa vierzig": "40", "eine Handvoll": "15",
                 "eine Woche": "1 Woche", "eine Minute": "1 Minute",
                 "und ein Viertel": "und 15",
                 "viertel vor": "minus 15",
                 "und eine halbe": "und 30",
                 "und drei Viertel": "und 45", "jetzt": "jetzt",
                 "um eins": "um 1",
                 "um Mitternacht": "um 23:59 Uhr",
                 "um Mittag": "um 12:00 PM",
                 "Heiligabend": "24. Dezember",
                 "Weihnachten": "25. Dezember",
                 "Stephanstag": "26. Dezember",
                 "Silvester": "31. Dezember",
                 "so schnell wie möglich": "jetzt",
                 "bald": "in 5 Minuten"
             }
             )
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
                    "septiembre", "octubre", "noviembre", "diciembre"],
             "pt": ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "agosto", "setembro", "outubro", "novembro", "dezembro"],
             "de": ["Januar", "Februar", "März", "April", "Mai", "Juni", "August", "September", "Oktober", "November", "Dezember"]
             }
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
                                "mañana": "mañana"}),
             "pt": OrderedDict({
                 "anteontem": "2 dias atrás",
                 "ontem": "ontem", "hoje": "hoje",
                 "depois de amanhã": "em 2 dias",
                 "amanhã": "amanhã", "amanhã de manhã": "amanhã de manhã"}),
             "de": OrderedDict({
                 "vorgestern": "vor 2 Tagen",
                 "gestern": "gestern", "heute": "heute",
                 "übermorgen": "in 2 Tagen",
                 "morgen": "morgen", "morgen früh": "morgen früh"})
             }

        return d[language]

    def future_indicator(self, language: str):
        d = {"it": {"tra"},
             "en": {"in"},
             "fr": {"dens"},
             "es": {"en"},
             "pt": {"em"},
             "de": {"in"}
             }

        return d[language]

    def past_indicator(self, language: str):
        d = {"it": {"fa"},
             "en": {"ago"},
             "fr": {"il y a"},
             "es": {"hace"},
             "pt": {"faz"},
             "de": {"vor"}
             }

        return d[language]

    def day_indicator(self, language: str):
        d = {"it": {"giorni", "giorno"},
             "en": {"day", "days"},
             "fr": {"jour", "jours"},
             "es": {"día", "días"},
             "pt": {"dia", "dias"},
             "de": {"tag", "tage"}
             }
        return d[language]

    def time_indicator(self, language: str):
        d = {"it": {"ore", "minuti", "secondi", "ora", "minuto", "secondo"},
             "en": {"hour", "hours", "minute", "minutes", "second", "seconds"},
             "fr": {"heures", "heur", "minute", "minutes", "secondes", "seconde"},
             "es": {"hora", "horas", "minuto", "minutos", "segundo", "segundos"},
             "pt": {"horas", "minutos", "segundos", "hora", "minuto", "segundo"},
             "de": {"Stunden", "Minuten", "Sekunden", "Stunde", "Minute", "Sekunde"}
             }

        return d[language]

    #TODO
    def preposition(self, language: str):
        d = {"it": {"di", "a", "da", "in", "con", "su", "per", "tra", "fra"},
             "en": {"for", "from", "to", "in", "with", "on", "by", "at", "about", "against", "among", "around", "before", "after", "during", "over", "under", "since", "until", "through", "into", "within", "without"},
             "es": {"de", "a", "desde", "en", "con", "sobre", "por", "para", "entre", "hacia", "hasta", "contra", "sin", "bajo", "sobre", "tras", "durante", "mediante", "acerca_de", "alrededor_de", "ante", "bajo", "cabe", "con", "contra", "desde"},
             "fr": {"de", "à", "dans", "avec", "sur", "pour", "par", "en", "vers", "entre", "contre", "sans", "sous", "chez", "devant", "derrière", "après", "avant", "pendant", "depuis", "jusqu'à", "jusqu_à", "à_travers", "au-dessus_de", "en_dehors_de", "autour_de"},
             "pt": {"de", "a", "da", "em", "com", "sobre", "por", "para", "entre", "contra", "sem", "sob", "perante", "atrás_de", "diante_de", "depois_de", "antes de", "durante", "desde", "até", "através_de", "dentro_de", "fora_de", "ao_redor_de"},
             "de": {"von", "zu", "aus", "in", "mit", "auf", "für", "durch", "zwischen", "gegen", "ohne", "unter", "über", "neben", "vor", "hinter", "nach", "bei", "seit", "bis", "durch", "innerhalb", "außerhalb", "um", "entlang"}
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
             "es": {"a_las", "a_la", "alrededor_de"},
             "pt": {"às", "em_direção_a"},
             "de": {"um", "gegen", "umher"}
             }  # tomorrow _at_ 3, 1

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
                    },
             "pt": {
                 "manhã": lambda: morning,
                 "no almoço": lambda: lunch,
                 "para o almoço": lambda: lunch,
                 "tarde": lambda: afternoon,
                 "para o jantar": lambda: evening,
                 "no jantar": lambda: evening,
                 "noite": lambda: night,
                 "imediatamente": lambda: Dictionary.just_now(time_range=exact_time_timerange, timezone_str=timezone_str),
                 "agora": lambda: Dictionary.just_now(time_range=exact_time_timerange, timezone_str=timezone_str)
             },
             "de": {
                 "Morgen": lambda: morning,
                 "Vormittag": lambda: morning,
                 "zum Mittagessen": lambda: lunch,
                 "für das Mittagessen": lambda: lunch,
                 "Nachmittag": lambda: afternoon,
                 "Abend": lambda: evening,
                 "zum Abendessen": lambda: evening,
                 "beim Abendessen": lambda: evening,
                 "Nacht": lambda: night,
                 "sofort": lambda: Dictionary.just_now(time_range=exact_time_timerange, timezone_str=timezone_str),
                 "so bald wie möglich": lambda: Dictionary.just_now(time_range=exact_time_timerange, timezone_str=timezone_str),
                 "unverzüglich": lambda: Dictionary.just_now(time_range=exact_time_timerange, timezone_str=timezone_str),
                 "jetzt": lambda: Dictionary.just_now(time_range=exact_time_timerange, timezone_str=timezone_str)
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
             "es": {"am": "AM", "por_la_mañana": "AM", "de_la_mañana": "AM", "por_la_tarde": "PM", "tarde": "PM", "noche": "PM"},
             "de": {"am": "AM", "vormittag": "AM", "pm": "PM", "nachmittag": "PM", "abend": "PM", "heute abend": "PM", "abendessen": "PM"},
             "pt": {"am": "AM", "manhã": "AM", "pm": "PM", "tarde": "PM", "noite": "PM", "esta noite": "PM", "jantar": "PM"}
             }

        return d[language]

    # FIRST_NAME
    def first_name_indicators(self, language: str) -> Dict:
        """
        Eg: "This is Alemi Mario" => this_is can have a name +2 index later
        :param language:
        :return:
        """
        d = {"it": {"mi_chiamo": 2, "mio_nome": 1, "mio_nome_è": 2, "sono": 2, "sono_la_dottoressa": 2, "sono_il_dottor": 2, "sono_la_signora": 2, "sono_il_signor": 2},
             "en": {"name": 3, "speaking": -2, "this_is": 2},
             "fr": {"c_est": 2, "nom": 2, "au_téléphone": -2, "suis": 1, "m_appelle": 1, "mappelle": 1, "appelle": 1, "à_l_appareil": -1},
             "es": {"llamo": 2, "nombre": 2, "soy": 1, "habla": 1},
             "pt": {"chamo": 2, "nome": 2, "sou": 1, "fala": 1},
             "de": {"heiße": 2, "Name": 2, "bin": 1, "spricht": 1}
             }
        return d[language]

    def people_indicators(self, language: str):
        d = {
            "it": {"tavolo_per": 1, "per": 1, "siamo_in": 1, "persone": -1, "persona": -1},
            "en": {"table_for": 1, "for": 1, "we_are": 1, "people": -1, "person": -1},
            "fr": {"table_pour": 1, "pour": 1, "personnes": -1, "personne": -1},
            "es": {"para": 1, "personas": -1, "persona": -1},
            "pt": {
                "mesa_para": 1, "para": 1, "estamos_em": 1, "pessoas": -1, "pessoa": -1
            },
            "de": {
                "Tisch_für": 1, "für": 1, "wir_sind_in": 1, "Personen": -1, "Person": -1
            }
        }
        return d[language]


    def excluded_words(self, language: str):
        d = {"it": {"l", "il", "lo", "la", "i", "gli", "le", "un", "uno", "una", "c"},
             "en": {"a", "the", "certain"},
             "fr": {"le", "un", "une"},
             "es": {"el", "la", "un"},
             "pt": {
                 "o", "a", "os", "as", "um", "uma"
             },
             "de": {
                 "der", "die", "das", "ein", "eines", "eine"
             }
             }
        return d[language]

    def translation_dict(self, word: str, language: str):
        v = {
            "en": {"if_useful_use": "If useful, you can use this information:",
                   "today_now_is": "Today's day and time is ",
                   "today": " today ", "tomorrow": " tomorrow ", "at": " at ", "now": " now ", "from_time": " from ", "to_time": " to ",
                   "and": " and ",
                   "our_opening_hours_are": " our opening hours are ",
                   "we_are_open": " we are open ",
                   "we_are_closed": " we are closed ",
                   "we_will_open": " we will open ",
                   "we_will_close": " we will close ",
                   "no_one_can_answer": " but unfortunately no one can answer "
                   },
            "it": {"if_useful_use": "Se utile, puoi usare questa informazione: ",
                   "today_now_is": "La data e l'ora di adesso sono ",
                   "today": " oggi ", "tomorrow": " domani ", "at": " alle ", "now": " ora ", "from_time": " dalle ", "to_time": " alle ",
                   "and": " e ",
                   "our_opening_hours_are": " i nostri orari di apertura sono ",
                   "we_are_open": " siamo aperti ",
                   "we_are_closed": " siamo chiusi ",
                   "we_will_open": " apriremo ",
                   "we_will_close": " chiuderemo ",
                   "no_one_can_answer": " ma purtroppo nessuno può rispondere "},
            "es": {"if_useful_use": "Si es útil, puedes usar esta información: ",
                   "today_now_is": "Fecha y hora de ahora es ",
                   "today": " hoy ", "tomorrow": " mañana ", "at": " a las ", "now": " ahora ", "from_time": " desde las ", "to_time": " hasta las ",
                   "and": " y ",
                   "our_opening_hours_are": " nuestro horario de apertura es ",
                   "we_are_open": " estamos abiertos ",
                   "we_are_closed": " estamos serrados ",
                   "we_will_open": " vamos abrir ",
                   "we_will_close": " vamos serrar ",
                   "no_one_can_answer": " pero desafortunadamente nadie puede contestar "},
            "fr": {"if_useful_use": "Si utile, tu peux utiliser cette information: ",
                   "today_now_is": "Le jour et l'heure d'aujourd'hui sont ",
                   "today": " aujourd'hui ", "tomorrow": " demain ", "at": " a ", "now": " maintenant ", "from_time": " depuis ", "to_time": " jusq'a ",
                   "and": " et ",
                   "our_opening_hours_are": " nos heures d'ouverture sont ",
                   "we_are_open": " nous son ouvert ",
                   "we_are_closed": " nous son fermée ",
                   "we_will_open": " nous ouvriron ",
                   "we_will_close": " nous fermeron ",
                   "no_one_can_answer": " mais malheureusement personne ne peut répondre "},
            "pt": {"if_useful_use": "Se útil, você pode usar esta informação: ",
                   "today_now_is": "A data e hora atuais são ",
                   "today": " hoje ", "tomorrow": " amanhã ", "at": " às ", "now": " agora ", "from_time": " das ", "to_time": " às ",
                   "and": " e ",
                   "our_opening_hours_are": " nosso horário de funcionamento é ",
                   "we_are_open": " estamos abertos ",
                   "we_are_closed": " estamos fechados ",
                   "we_will_open": " abriremos ",
                   "we_will_close": " fecharemos ",
                   "no_one_can_answer": " mas infelizmente ninguém pode responder "},
            "de": {"if_useful_use": "Wenn nützlich, können Sie diese Information verwenden: ",
                   "today_now_is": "Das heutige Datum und die Uhrzeit sind ",
                   "today": " heute ", "tomorrow": " morgen ", "at": " um ", "now": " jetzt ", "from_time": " von ", "to_time": " bis ",
                   "and": " und ",
                   "our_opening_hours_are": " unsere Öffnungszeiten sind ",
                   "we_are_open": " wir sind geöffnet ",
                   "we_are_closed": " wir sind geschlossen ",
                   "we_will_open": " wir werden öffnen ",
                   "we_will_close": " wir werden schließen ",
                   "no_one_can_answer": " aber leider kann niemand antworten "}
        }
        return v[language].get(word, word.replace("_", " "))

    @staticmethod
    def just_now(time_range: int, timezone_str: str):
        now_ = arrow.now().to(timezone_str)
        return now_.datetime.hour, now_.datetime.minute, time_range

    @staticmethod
    def today(timezone_str: str):
        now_ = arrow.now().to(timezone_str)
        return now_.datetime.hour, now_.datetime.minute, 0

