from typing import Optional
import arrow
import datetime
from datetime import timezone
from nlp.dictionary import Dictionary
import dateparser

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

        if round_to_minutes > 0:
            at_hour = f"ore {date.hour}"
        else:
            at_hour = f"ore {date.hour}"

        if date.datetime.date() == arrow.now().datetime.date()  and not absolute_datetime:
            if field == 'date':
                day = "oggi"
            else:
                day = "di oggi"
        else:
            if field == 'date':
                day = f"il giorno {date.format('dddd', locale=language)} {date.day} {date.format('MMMM', locale=language)}"
            else:
                day = f"del giorno {date.format('dddd', locale=language)} {date.day} {date.format('MMMM', locale=language)}"
        if field is None:
            return f"le {at_hour}{and_min}  {day}"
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
            and_min = "o' clock"
        else:
            and_min = f":{date.minute:02d}"

        if date.datetime.date() == arrow.now().datetime.date() and not absolute_datetime:
            day = " today "
        else:
            day = f"{date.format('dddd', locale=language)}  {date.day} {date.format('MMMM', locale=language)}"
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
        else:
            day = f"{date.format('dddd', locale=language)}  {date.day} {date.format('MMMM', locale=language)}"
        if field is None:
            return f"les {date.hour} heur {and_min} du {day}"
        elif field == "time":
            return f"{date.hour} heur {and_min}"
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

        if round_to_minutes > 0:
            at_hour = f"{date.hour} "
        else:
            at_hour = f"{date.hour} "

        if date.datetime.date() == arrow.now().datetime.date() and not absolute_datetime:
            if field == 'date':
                day = "hoy"
            else:
                day = "de hoy"
        else:
            if field == 'date':
                day = f"el día {date.format('dddd', locale=language)} {date.day} {date.format('MMMM', locale=language)}"
            else:
                day = f"del día {date.format('dddd', locale=language)} {date.day} {date.format('MMMM', locale=language)}"
        if field is None:
            return f"las {at_hour}{and_min}  {day}"
        elif field == "time":
            return f"{at_hour}{and_min}"
        elif field == "date":
            return day
    else:
        return f"{date.hour}:{date.minute}, {date.day}/{date.month}/{date.year}"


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


def google_business_open(periods: dict, language: str, date: Optional[datetime.datetime] = None):
    """
    Computes if it's open or closed at given date (now if date=None), and when it will
    change status after the given date.

    Period is smt like:

    [{'close': {'day': 0, 'time': '1500'}, 'open': {'day': 0, 'time': '1300'}},
     {'close': {'day': 1, 'time': '0000'}, 'open': {'day': 0, 'time': '1900'}},
     {'close': {'day': 2, 'time': '0000'}, 'open': {'day': 1, 'time': '1900'}},
     {'close': {'day': 3, 'time': '0000'}, 'open': {'day': 2, 'time': '1900'}},
     {'close': {'day': 4, 'time': '0000'}, 'open': {'day': 3, 'time': '1900'}},
     {'close': {'day': 5, 'time': '0000'}, 'open': {'day': 4, 'time': '1900'}},
     {'close': {'day': 6, 'time': '0000'}, 'open': {'day': 5, 'time': '1900'}},
     {'close': {'day': 0, 'time': '0000'}, 'open': {'day': 6, 'time': '1900'}}]

     [{'close': {'day': 1, 'time': '1400'}, 'open': {'day': 1, 'time': '1000'}},
 {'close': {'day': 1, 'time': '1900'}, 'open': {'day': 1, 'time': '1500'}},
 {'close': {'day': 2, 'time': '1400'}, 'open': {'day': 2, 'time': '1000'}},
 {'close': {'day': 2, 'time': '1900'}, 'open': {'day': 2, 'time': '1500'}},
 {'close': {'day': 3, 'time': '1400'}, 'open': {'day': 3, 'time': '1000'}},
 {'close': {'day': 3, 'time': '1900'}, 'open': {'day': 3, 'time': '1500'}},
 {'close': {'day': 4, 'time': '1400'}, 'open': {'day': 4, 'time': '1000'}},
 {'close': {'day': 4, 'time': '1900'}, 'open': {'day': 4, 'time': '1500'}},
 {'close': {'day': 5, 'time': '1400'}, 'open': {'day': 5, 'time': '1000'}},
 {'close': {'day': 5, 'time': '1900'}, 'open': {'day': 5, 'time': '1500'}}]

[{'close': {'day': 1, 'time': '0030'}, 'open': {'day': 0, 'time': '1000'}},
 {'close': {'day': 2, 'time': '0030'}, 'open': {'day': 1, 'time': '1000'}},
 {'close': {'day': 3, 'time': '0030'}, 'open': {'day': 2, 'time': '1000'}},
 {'close': {'day': 4, 'time': '0030'}, 'open': {'day': 3, 'time': '1000'}},
 {'close': {'day': 5, 'time': '0030'}, 'open': {'day': 4, 'time': '1000'}},
 {'close': {'day': 6, 'time': '0030'}, 'open': {'day': 5, 'time': '1000'}},
 {'close': {'day': 0, 'time': '0030'}, 'open': {'day': 6, 'time': '1000'}}]


    Birrificio Italiano: ChIJlQACitvGhkcR8CeI7dZrbdA
    Galleria (chiude dopo 00:00): ChIJjcBseK7GhkcRHlZ7PBALSOU
    3.0: ChIJawuuYiXpf0cRu8UH0NQwRo8
    Trippa: ChIJaa0ThCHEhkcRI1IK3ek_ePw
    gmaps = googlemaps.Client(key='AIzaSyDXW-x1m1W9C-peAj1RES0u-6cjF6MdZmY'
    google_maps_results = gmaps.place(place_id='ChIJaa0ThCHEhkcRI1IK3ek_ePw', language='it')

    :return bool(is open at date), datetime of next status change
    """
    language = language[:2]
    dictionary = Dictionary()
    if date is None:
        date = arrow.now()

    date_day_time = date.format("dHHmm")
    date_day_of_week = date.format("d")

    opening_times = sorted([int(str(p["open"]["day"])+ p["open"]["time"]) for p in periods])
    closing_times = sorted([int(str(p["close"]["day"])+ p["close"]["time"]) for p in periods])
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

    status_change_datetime = arrow.get(dateparser.parse(f"in {number_of_days_status_change} day at {time_change}"))

    return is_open, status_change_datetime
