from typing import Optional
import arrow
import datetime
from datetime import timezone

# Last modified 19:09 22.04.2022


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


