from nlp.dictionary import Dictionary
from typing import Optional, List, Tuple
import arrow
import datetime
from datetime import timezone
import dateparser
from collections import OrderedDict
import logging

# Last modified 19.08.2022


def humanize_arrow(date: arrow.arrow.Arrow,
                   language: str,
                   round_to_minutes: int = 1,
                   field: Optional[str] = None,
                   absolute_datetime: bool = False):
    """
    If modified: has to be modified also in crm-service (TODO: make a package)
    :param date:
    :param language:
    :param round_to_minutes:
    :param field: "date", "time" or None (both)
    :param absolute_datetime: don't use "today", "tomorrow" etc
    :return:
    """
    assert field in {"date", "time", None}
    old_date = date
    language = language.lower()

    if round_to_minutes > 0:
        date += arrow.arrow.timedelta(minutes=int(round_to_minutes/2))
        date -= arrow.arrow.timedelta(minutes=date.minute % round_to_minutes,
                                      seconds=date.second,
                                      microseconds=date.microsecond)
    now = datetime.datetime.now(timezone.utc).astimezone()

    if language[:2] == "it":
        if abs(now - old_date).total_seconds() < 60 and not absolute_datetime:
            if field is None or field == "time":
                return "adesso"
            else:
                return "oggi"
        if date.minute == 0:
            and_min = ''
        else:
            and_min = f":{date.minute:02d}"
        at_hour = f"ore {date.hour}"

        if date.datetime.date() == arrow.now().datetime.date() and not absolute_datetime:
            day = "oggi"
        elif date.datetime.date() - arrow.now().datetime.date() == datetime.timedelta(days=1) and not absolute_datetime:
            day = "domani"
        else:
            day = f"{date.format('dddd', locale=language)} {date.day} {date.format('MMMM', locale=language)} {date.format('YYYY')}"
        if field is None:
            return f"{day} alle {at_hour}{and_min}"
        elif field == "time":
            return f"{at_hour}{and_min}"
        elif field == "date":
            return day
    elif language[:2] == "en":
        if abs(now - old_date).total_seconds() < 60 and not absolute_datetime:
            if field is None or field == "time":
                return "now"
            else:
                return "today"

        if date.minute == 0:
            and_min = "o'clock"
        else:
            and_min = f":{date.minute:02d}"

        if date.datetime.date() == arrow.now().datetime.date() and not absolute_datetime:
            day = " today "
        elif date.datetime.date() - arrow.now().datetime.date() == datetime.timedelta(days=1) and not absolute_datetime:
            day = " tomorrow "
        else:
            day = f"{date.format('dddd', locale=language)}, {date.format('MMMM', locale=language)} {date.day}  {date.format('YYYY')}"
        if field is None:
            return f" {day} at {date.hour}{and_min}"
        elif field == "time":
            return f"{date.hour}{and_min}"
        elif field == "date":
            return day

    elif language[:2] == "fr":
        if abs(now - old_date).total_seconds() < 60 and not absolute_datetime:
            if field is None or field == "time":
                return "maintenant"
            else:
                return "aujourd'hui"
        and_min = date.minute

        if date.datetime.date() == arrow.now().datetime.date() and not absolute_datetime:
            day = " aujourd'hui "
        elif date.datetime.date() - arrow.now().datetime.date() == datetime.timedelta(days=1) and not absolute_datetime:
            day = "demain"
        else:
            day = f"{date.format('dddd', locale=language)}  {date.day} {date.format('MMMM', locale=language)} {date.format('YYYY')}"
        if field is None:
            return f"{day} à {date.hour} heur {and_min}"
        elif field == "time":
            return f"{date.hour} heurs {and_min}"
        elif field == "date":
            return day
    elif language[:2] == "es":
        if abs(now - old_date).total_seconds() < 60 and not absolute_datetime:
            if field is None or field == "time":
                return "ahora"
            else:
                return "hoy"

        if date.minute == 0:
            and_min = ''
        else:
            and_min = f":{date.minute:02d}"
        at_hour = f"{date.hour}"

        if date.datetime.date() == arrow.now().datetime.date() and not absolute_datetime:
            if field == 'date':
                day = "hoy"
            else:
                day = "de hoy"
        elif date.datetime.date() - arrow.now().datetime.date() == datetime.timedelta(days=1) and not absolute_datetime:
            day = "mañana"
        else:
            day = f"{date.format('dddd', locale=language)} {date.day} {date.format('MMMM', locale=language)} {date.format('YYYY')}"
        if field is None:
            return f"{day} a las {at_hour}{and_min}"
        elif field == "time":
            return f"{at_hour}{and_min}"
        elif field == "date":
            return day

    elif language[:2] == "de":
        if abs(now - old_date).total_seconds() < 60 and not absolute_datetime:
            if field is None or field == "time":
                return "jetzt"
            else:
                return "heute"
    if date.minute == 0:
        and_min = "Uhr"
    else:
        and_min = f":{date.minute:02d}"

    if date.datetime.date() == arrow.now().datetime.date() and not absolute_datetime:
        day = " heute "
    elif date.datetime.date() - arrow.now().datetime.date() == datetime.timedelta(days=1) and not absolute_datetime:
        day = " morgen "
    else:
        day = f"{date.format('dddd', locale=language)}  {date.day} {date.format('MMMM', locale=language)} {date.format('YYYY')}"
    if field is None:
        return f" {day} um {date.hour}{and_min}"
    elif field == "time":
        return f"{date.hour}{and_min}"
    elif field == "date":
        return day
    elif language[:2] == "pt":
        if abs(now - old_date).total_seconds() < 60 and not absolute_datetime:
            if field is None or field == "time":
                return "agora"
            else:
                return "hoje"

    if date.minute == 0:
        and_min = "em ponto"
    else:
        and_min = f":{date.minute:02d}"
    if date.datetime.date() == arrow.now().datetime.date() and not absolute_datetime:
        day = " hoje "
    elif date.datetime.date() - arrow.now().datetime.date() == datetime.timedelta(days=1) and not absolute_datetime:
        day = " amanhã "
    else:
        day = f"{date.format('dddd', locale=language)}  {date.day} {date.format('MMMM', locale=language)} {date.format('YYYY')}"
    if field is None:
        return f" {day} às {date.hour}{and_min}"
    elif field == "time":
        return f"{date.hour}{and_min}"
    elif field == "date":
        return day
    else:
        if field is None:
            return f"{date.format('dddd', locale=language)}  {date.day} {date.format('MMMM', locale=language)}  {date.format('YYYY')} {date.format('HH:mm')}"
        elif field == "time":
            return f"{date.format('HH:mm')}"
        elif field == "date":
            return f"{date.format('dddd', locale=language)}  {date.day} {date.format('MMMM', locale=language)} {date.format('YYYY')}"


def relativize_date(date: arrow.arrow.Arrow,
                    language: str):
    """

    :param date:
    :param language:
    :return:
    """

    try:
        r = date.humanize(locale=language)
    except ValueError:  # Italian has problems with weeks (arrow 15.6 should have solved it)
        try:
            r = date.humanize(locale=language, granularity=["day"])
        except ValueError:  # unknown locale
            r = date.humanize()
    return r


def check_business_open(periods: list,
                        humanize: bool,
                        timezone: str,
                        logger: logging.Logger,
                        language: Optional[str] = None,
                        datetime_str: Optional[str] = None,
                        hhmm_day_start="0400"
                        ) -> Optional[dict]:
    """


    :param periods:
    :param humanize:
    :param timezone:
    :param language:
    :param datetime_str:
    :param hhmm_day_start:
    :return:
    """
    if datetime_str is None:
        is_now = True
        date = arrow.now(timezone)
    else:
        is_now = False
        date = arrow.get(datetime_str)
    dictionary = Dictionary()
    logger.debug(f"check_business_open. Checking opening for date {date}")

    is_open_datetime, change_status_datetime = google_business_open(
        periods=periods,
        timezone=timezone,
        logger=logger,
        date=date,
        full_day=False,
        hhmm_day_start=hhmm_day_start
    )

    is_open_day, change_status_day = google_business_open(
        periods=periods,
        timezone=timezone,
        logger=logger,
        date=date,
        full_day=True,
        hhmm_day_start=hhmm_day_start
    )

    if is_open_day is None:  # No idea if it's open or close
        return None

    if humanize and change_status_datetime is not None:
        if change_status_datetime.format("YYYY-MM-DD") == date.format("YYYY-MM-DD"):
            field = "time"
            at = dictionary.translation_dict(word="at", language=language)
        else:
            field = None
            at = ""
        #TODO humanized_status_datetime lo facciamo un po' più scarno ma direttamente nella DT. humanized_next_change_status_datetime per ora deve restare qui perché è più complesso
        if is_open_datetime:
            humanized_status_datetime = humanize_arrow(date, language=language, absolute_datetime=False) + dictionary.translation_dict(word="we_are_open", language=language)

            humanized_next_change_status_datetime = dictionary.translation_dict(word="we_will_close", language=language) + at + humanize_arrow(date=change_status_datetime, language=language, field=field) + ". "
        else:
            humanized_status_datetime = humanize_arrow(date, language=language, absolute_datetime=False) + dictionary.translation_dict(word="we_are_closed", language=language)

            humanized_next_change_status_datetime = dictionary.translation_dict(word="we_will_open", language=language) + at + humanize_arrow(date=change_status_datetime, language=language, field=field, round_to_minutes=0) + ". "

        if is_open_day:
            humanized_status_day = humanize_arrow(date, language=language, field="date") + dictionary.translation_dict(word="we_are_open", language=language)
        else:
            humanized_status_day = humanize_arrow(date, language=language, field="date") + dictionary.translation_dict(word="we_are_closed", language=language)

        result = {"OPEN_DATETIME": str(is_open_datetime).lower(),
                  "OPEN_STATUS_CHANGE_DATETIME": change_status_datetime.format("YYYY-MM-DDTHH:mm"),
                  "OPEN_DAY": str(is_open_day).lower(),
                  #"HUMANIZED_STATUS_DATETIME": humanized_status_datetime,
                  #"HUMANIZED_STATUS_DAY": humanized_status_day,
                  "HUMANIZED_NEXT_CHANGE_STATUS_DATETIME": humanized_next_change_status_datetime
                  }

    else:
        if change_status_datetime is not None:
            result = {"OPEN_DATETIME": str(is_open_datetime).lower(),
                      "OPEN_STATUS_CHANGE_DATETIME": change_status_datetime.format("YYYY-MM-DDTHH:mm"),
                      "OPEN_DAY": str(is_open_day).lower()
                      }
        else:
            result = {"OPEN_DATETIME": str(is_open_datetime).lower(),
                      "OPEN_DAY": str(is_open_day).lower()
                      }

    return {"result": result}

def google_business_open(periods: list,
                         timezone: str,
                         logger: logging.Logger,
                         date: Optional[arrow.arrow.Arrow] = None,
                         full_day: bool = False,
                         hhmm_day_start ="0400") -> Tuple[Optional[bool], Optional[arrow.arrow.Arrow]]:
    """
    Computes if it's open or closed at given date (now if date=None), and when it will
    change status after the given date.

    periods is smt like:

    24/7: [{'open': {'day': 0, 'time': '0000'}}]

    [{"close": {"day": 0, "time": "1500"}, "open": {"day": 0, "time": "1300"}},
     {"close": {"day": 1, "time": "0000"}, "open": {"day": 0, "time": "1900"}},
     {"close": {"day": 2, "time": "0000"}, "open": {"day": 1, "time": "1900"}},
     {"close": {"day": 3, "time": "0000"}, "open": {"day": 2, "time": "1900"}},
     {"close": {"day": 4, "time": "0000"}, "open": {"day": 3, "time": "1900"}},
     {"close": {"day": 5, "time": "0000"}, "open": {"day": 4, "time": "1900"}},
     {"close": {"day": 6, "time": "0000"}, "open": {"day": 5, "time": "1900"}},
     {"close": {"day": 0, "time": "0000"}, "open": {"day": 6, "time": "1900"}}]

     [{"close": {"day": 1, "time": "1400"}, "open": {"day": 1, "time": "1000"}},
 {"close": {"day": 1, "time": "1900"}, "open": {"day": 1, "time": "1500"}},
 {"close": {"day": 2, "time": "1400"}, "open": {"day": 2, "time": "1000"}},
 {"close": {"day": 2, "time": "1900"}, "open": {"day": 2, "time": "1500"}},
 {"close": {"day": 3, "time": "1400"}, "open": {"day": 3, "time": "1000"}},
 {"close": {"day": 3, "time": "1900"}, "open": {"day": 3, "time": "1500"}},
 {"close": {"day": 4, "time": "1400"}, "open": {"day": 4, "time": "1000"}},
 {"close": {"day": 4, "time": "1900"}, "open": {"day": 4, "time": "1500"}},
 {"close": {"day": 5, "time": "1400"}, "open": {"day": 5, "time": "1000"}},
 {"close": {"day": 5, "time": "1900"}, "open": {"day": 5, "time": "1500"}}]

[{"close": {"day": 1, "time": "0030"}, "open": {"day": 0, "time": "1000"}},
 {"close": {"day": 2, "time": "0030"}, "open": {"day": 1, "time": "1000"}},
 {"close": {"day": 3, "time": "0030"}, "open": {"day": 2, "time": "1000"}},
 {"close": {"day": 4, "time": "0030"}, "open": {"day": 3, "time": "1000"}},
 {"close": {"day": 5, "time": "0030"}, "open": {"day": 4, "time": "1000"}},
 {"close": {"day": 6, "time": "0030"}, "open": {"day": 5, "time": "1000"}},
 {"close": {"day": 0, "time": "0030"}, "open": {"day": 6, "time": "1000"}}]


    Birrificio Italiano: ChIJlQACitvGhkcR8CeI7dZrbdA
    Galleria (chiude dopo 00:00): ChIJjcBseK7GhkcRHlZ7PBALSOU
    Lo zio, aperto 24/7: ChIJZ8yG1lILGhMRASub_umey4E
    3.0: ChIJawuuYiXpf0cRu8UH0NQwRo8
    Trippa: ChIJaa0ThCHEhkcRI1IK3ek_ePw
import googlemaps
gmaps = googlemaps.Client(key='AIzaSyDXW-x1m1W9C-peAj1RES0u-6cjF6MdZmY')
google_maps_results = gmaps.place(place_id='ChIJaa0ThCHEhkcRI1IK3ek_ePw', language='it')

    if returns None it does not know and shuts up, but assumes it's open
    :return bool(is open at date), optional(arrow of next status change)
    """
    if date is None:
        date = arrow.now(timezone)
    else:
        date = date

    # Google has Sunday = 0 while format("d") has Monday = 1 and Sunday = 7
    def get_google_day_week(dt) -> str:
        return str(int(date.format("d")) % 7)

    date_day_of_week = get_google_day_week(date)
    if not full_day:
        date_day_time = date_day_of_week + date.format("HHmm")
    else:
        date_day_time = date_day_of_week + hhmm_day_start

    if len(periods) == 0:
        return None, None

    try:
        opening_times = sorted([int(str(p["open"]["day"]) + p["open"]["time"].replace(":", "")) for p in periods])
    except:
        # It should never happen, but Google gives nothing for sure
        return None, None

    try:
        closing_times = sorted([int(str(p["close"]["day"]) + p["close"]["time"].replace(":", "")) for p in periods])
    except KeyError:
        # Business open 24/7 have one open and no close
        return True, None

    # is_open at day 0, 00:00:
    is_open = closing_times[0] < opening_times[0]
    status_change_time = sorted(opening_times + closing_times)

    before_date = [p for p in status_change_time if p <= int(date_day_time)]
    after_date = [p for p in status_change_time if p > int(date_day_time)]

    if len(before_date) % 2 == 1:
        is_open = not is_open

    if len(after_date) > 0:
        number_of_days_status_change = (int(f"{after_date[0]:05d}"[0]) - int(date_day_of_week)) % 7
        time_change = f"{after_date[0]:05d}"[1:3] + ":" + f"{after_date[0]:05d}"[3:5]
    else:
        number_of_days_status_change = (int(f"{before_date[0]:05d}"[0]) - int(date_day_of_week)) % 7
        time_change = f"{before_date[0]:05d}"[1:3] + ":" + f"{before_date[0]:05d}"[3:5]

    status_change_datetime = (date + arrow.parser.timedelta(days=number_of_days_status_change)).replace(minute=int(time_change.split(":")[1]), hour=int(time_change.split(":")[0]))

    if full_day is False:
        return is_open, status_change_datetime
    else:
        if is_open:  # if it's open at 4am...
            return is_open, status_change_datetime
        else:
            if get_google_day_week(status_change_datetime) == date_day_of_week:
                return not is_open, status_change_datetime  # this day is open and opens at status
            else:
                return is_open, status_change_datetime  # this day is closed but opens at status

def humanize_opening_hours(weekday_text: List[str], language: str):
    """
weekday_text = ["lunedì: 10:00–14:00, 15:00–19:00", "martedì: 10:00–14:00, 15:00–19:00",
 "mercoledì: 10:00–14:00, 15:00–19:00", "giovedì: 10:00–14:00, 15:00–19:00", "venerdì: 10:00–14:00, 15:00–19:00", "sabato: Chiuso", "domenica: Chiuso"]

weekday_text= ["lunedì: Aperto 24 ore su 24", "martedì: Aperto 24 ore su 24", "mercoledì: Aperto 24 ore su 24", "giovedì: Aperto 24 ore su 24", "venerdì: Aperto 24 ore su 24", "sabato: Aperto 24 ore su 24", "domenica: Aperto 24 ore su 24"]

    """
    if len(weekday_text) == 0:
        return None
    dictionary = Dictionary()

    h = OrderedDict()
    for d, t in [w.split(':', 1) for w in weekday_text]:
        h[t] = (h.get(t, '') + ' ' + d + ',').strip()

    if len(h) > 0:
        opening_hours = dictionary.translation_dict("our_opening_hours_are", language) + " "
        for times, days in h.items():
            opening_hours += days.strip().strip(',') + " "
            time_list = []
            for slot in times.split(','):
                if len(slot.split("–")) > 1:
                    time_list.append(dictionary.translation_dict("from_time", language) + " " + humanize_arrow(arrow.get(dateparser.parse(f"today at {slot.split('–')[0]}")), language=language, field='time') + " " + dictionary.translation_dict("to_time", language) + " " + humanize_arrow(arrow.get(dateparser.parse(f"today at {slot.split('–')[1]}")), language=language, field='time'))
                else:
                    time_list.append(times)
            opening_hours += f" {dictionary.translation_dict('and', language)} ".join(time_list).strip() + ". "

        return opening_hours.strip(". ") + ", "
    else:
        return None
