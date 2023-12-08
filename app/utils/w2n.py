# Downloaded originally from https://github.com/akshaynagpal/w2n
from typing import Optional, List
import re

number_systems = {"en": {
    'zero': 0,
    '1st': 1,
    'first': 1,
    'one': 1,
    'two': 2,
    '2nd': 2,
    'second': 2,
    'three': 3,
    '3rd': 3,
    'third': 3,
    'four': 4,
    'five': 5,
    'six': 6,
    'seven': 7,
    'eight': 8,
    'nine': 9,
    'ten': 10,
    'eleven': 11,
    'twelve': 12,
    'thirteen': 13,
    'fourteen': 14,
    'fifteen': 15,
    'sixteen': 16,
    'seventeen': 17,
    'eighteen': 18,
    'nineteen': 19,
    'twenty': 20,
    'thirty': 30,
    'forty': 40,
    'fifty': 50,
    'sixty': 60,
    'seventy': 70,
    'eighty': 80,
    'ninety': 90,
    'hundred': 100,
    'thousand': 1000,
    'million': 1000000,
    'billion': 1000000000,
    'point': '.'
    },
    "it": {
        'zero': 0,
        'uno': 1,
        'una': 1,
        # con regex, non tokens:
        # 'un minuto': "1 minuto",
        # "un'ora": "1 ora",
        # " ore una": " ore 1",
        # "all'una": "alle ore 1",
        # 'un giorno': "1 giorno",
        # 'una settimana': "1 settimana",
        # " e mezza": "e 30",
        # "e un quarto": "e 15",
        # "e tre quarti": "e 45",
        # "e 1 quarto": "e 15",
        # "e 3 quarti": "e 45",
        'due': 2,
        'tre': 3,
        'quattro': 4,
        'cinque': 5,
        'sei': 6,
        # regex... 'una mezza dozzina': 6,
        'sette': 7,
        'otto': 8,
        'nove': 9,
        'dieci': 10,
        'una decina di': 10,
        'unidici': 11,
        'dodici': 12,
        # regex... 'una dozzina di': 12,
        'tredici': 13,
        'quattordici': 14,
        'quindici': 15,
        'sedici': 16,
        'diciassette': 17,
        'diciotto': 18,
        'diciannove': 19,
        'venti': 20,
        # regex... 'una ventina di': 20,
        'ventuno': 21,
        'ventidue': 22,
        'ventitre': 23,
        'ventitrè': 23,
        'ventiquattro': 24,
        'venticinque': 25,
        'ventisei': 26,
        'ventisette': 27,
        'ventotto': 28,
        'ventinove': 29,
        'trenta': 30,
        # regex... 'una trentina di': 30,
        'trentuno': 31,
        'trentadue': 32,
        'trentatre': 33,
        'trentatré': 33,
        'trentatrè': 33,
        'trentaquattro': 34,
        'trentacinque': 35,
        'trentasei': 36,
        'trentasette': 37,
        'trentotto': 38,
        'trentanove': 39,
        'quaranta': 40,
        'quarantuno': 41,
        'quarantadue': 42,
        'quarantatre': 43,
        'quarantatré': 43,
        'quarantatrè': 43,
        'quarantaquattro': 44,
        'quarantacinque': 45,
        'quarantasei': 46,
        'quarantasette': 47,
        'quarantotto': 48,
        'quarantanove': 49,
        'cinquanta': 50,
        'cinquantuno': 51,
        'cinquantadue': 52,
        'cinquantatre': 53,
        'cinquantatré': 53,
        'cinquantatrè': 53,
        'cinquantaquattro': 54,
        'cinquantacinque': 55,
        'cinquantasei': 56,
        'cinquantasette': 57,
        'cinquantotto': 58,
        'cinquantanove': 59,
        'sessanta': 60,
        'settanta': 70,
        'ottanta': 80,
        'novanta': 90,
        'cento': 100,
        'mille': 1000,
        'duemila': 2000,
        'tremila': 3000,
        'quattromila': 4000,
        'milione': 1000000,
        'miliardo': 1000000000,
        'virgola': '.'
    },
    "fr": {
        'zéro': 0,
        'un': 1,
        'deux': 2,
        'trois': 3,
        'quatre': 4,
        'cinq': 5,
        'six': 6,
        'sept': 7,
        'huit': 8,
        'neuf': 9,
        'dix': 10,
        'onze': 11,
        'douze': 12,
        'treize': 13,
        'quatorze': 14,
        'quinze': 15,
        'seize': 16,
        'dix-sept': 17,
        'dix-huit': 18,
        'dix-neuf': 19,
        'vingt': 20,
        'trente': 30,
        'quarante': 40,
        'cinquante': 50,
        'soixante': 60,
        'soixante-dix': 70,
        'quatre-vingts': 80,
        'quatre-vingt-dix': 90,
        'cent': 100,
        'mille': 1000,
        'million': 1000000,
        'milliard': 1000000000,
        'point': '.'
    },
    "es": {
        'cero': 0,
        'uno': 1,
        'dos': 2,
        'tres': 3,
        'cuatro': 4,
        'cinco': 5,
        'seis': 6,
        'siete': 7,
        'ocho': 8,
        'nueve': 9,
        'diez': 10,
        'once': 11,
        'doce': 12,
        'trece': 13,
        'catorce': 14,
        'quince': 15,
        'dieciséis': 16,
        'diecisiete': 17,
        'dieciocho': 18,
        'diecinueve': 19,
        'veinte': 20,
        'treinta': 30,
        'cuarenta': 40,
        'cincuenta': 50,
        'sesenta': 60,
        'setenta': 70,
        'ochenta': 80,
        'noventa': 90,
        'cien': 100,
        'mil': 1000,
        'millón': 1000000,
        'mil millones': 1000000000,
        'punto': '.'
    },
    "pt": {
        'zero': 0,
        '1o': 1,
        'primeiro': 1,
        'um': 1,
        'dois': 2,
        '2o': 2,
        'segundo': 2,
        'três': 3,
        '3o': 3,
        'terceiro': 3,
        'quatro': 4,
        'cinco': 5,
        'seis': 6,
        'sete': 7,
        'oito': 8,
        'nove': 9,
        'dez': 10,
        'onze': 11,
        'doze': 12,
        'treze': 13,
        'catorze': 14,
        'quinze': 15,
        'dezesseis': 16,
        'dezessete': 17,
        'dezoito': 18,
        'dezenove': 19,
        'vinte': 20,
        'trinta': 30,
        'quarenta': 40,
        'cinquenta': 50,
        'sessenta': 60,
        'setenta': 70,
        'oitenta': 80,
        'noventa': 90,
        'cem': 100,
        'mil': 1000,
        'milhão': 1000000,
        'bilhão': 1000000000,
        'ponto': '.'
    },
    "de": {
        'null': 0,
        '1.': 1,
        'erster': 1,
        'eins': 1,
        'zwei': 2,
        '2.': 2,
        'zweiter': 2,
        'drei': 3,
        '3.': 3,
        'dritter': 3,
        'vier': 4,
        'fünf': 5,
        'sechs': 6,
        'sieben': 7,
        'acht': 8,
        'neun': 9,
        'zehn': 10,
        'elf': 11,
        'zwölf': 12,
        'dreizehn': 13,
        'vierzehn': 14,
        'fünfzehn': 15,
        'sechzehn': 16,
        'siebzehn': 17,
        'achtzehn': 18,
        'neunzehn': 19,
        'zwanzig': 20,
        'dreißig': 30,
        'vierzig': 40,
        'fünfzig': 50,
        'sechzig': 60,
        'siebzig': 70,
        'achtzig': 80,
        'neunzig': 90,
        'hundert': 100,
        'tausend': 1000,
        'Million': 1000000,
        'Milliarde': 1000000000,
        'Punkt': '.'
        }
    }

decimal_words_lan = {
    "en":
        ['zero', 'one', 'two', 'three', 'four', 'five', 'six', 'seven', 'eight', 'nine'],
    "it":
        ['zero', 'uno', 'due', 'tre', 'quattro', 'cinque', 'sei', 'sette', 'otto', 'nove'],
    "es":
        ['cero', 'uno', 'dos', 'tres', 'cuatro', 'cinco', 'seis', 'siete', 'ocho', 'nueve'],
    "fr":
        ['zéro', 'un', 'deux', 'trois', 'quatre', 'cinq', 'six', 'sept', 'huit', 'neuf'],
    "pt":
        ['zero', 'um', 'dois', 'três', 'quatro', 'cinco', 'seis', 'sete', 'oito', 'nove'],
    "de":
        ['null', 'eins', 'zwei', 'drei', 'vier', 'fünf', 'sechs', 'sieben', 'acht', 'neun']
}



def tokens2numbers(tokens: List[str], language: str) -> (List[str], List[int]):
    """

    :param tokens:
    :param language: 'it', 'en'
    :return: tokens with words in numbers if possible, plus indexes of the numbers, numbers
    """

    def is_int(n: str) -> bool:
        try:
            return type(int(n)) == int
        except ValueError:
            return False

    # TODO un'ora, un minuto, un giorno, una settimana, un mese -> to num
    new_tokens = []
    num_indexes = []
    numbers = []
    for i, t in enumerate(tokens):
        t = str(number_systems[language].get(t, t)).lower()
        is_number = is_int(t)
        if is_number:
            new_tokens.append(t)
            num_indexes.append(i)
            numbers.append(int(t))
        else:
            removed_th = re.sub('th$', '', t)
            is_ordinal = is_int(removed_th)
            if is_ordinal:
                new_tokens.append(removed_th)
                num_indexes.append(i)
                numbers.append(int(is_ordinal))
            else:
                new_tokens.append(t)

    return new_tokens, num_indexes, numbers


def number_formation(number_words, language: str):
    """
    function to form numeric multipliers for million, billion, thousand etc.

    :param number_words:
    :param language:
    :return:
    """
    assert language in {'en', 'it'}
    numbers = []
    for number_word in number_words:
        numbers.append(number_systems[language][number_word])
    if len(numbers) == 4:
        return (numbers[0] * numbers[1]) + numbers[2] + numbers[3]
    elif len(numbers) == 3:
        return numbers[0] * numbers[1] + numbers[2]
    elif len(numbers) == 2:
        if 100 in numbers:
            return numbers[0] * numbers[1]
        else:
            return numbers[0] + numbers[1]
    else:
        return numbers[0]


def get_decimal_sum(decimal_digit_words, language: str):
    """
    function to convert post decimal digit words to numerical digits
    input: list of strings
    output: double
    """
    assert language in ['en', 'it']
    decimal_number_str = []
    for dec_word in decimal_digit_words:
        if dec_word not in decimal_words_lan[language]:
            return 0
        else:
            decimal_number_str.append(number_systems[language][dec_word])
    final_decimal_string = '0.' + ''.join(map(str, decimal_number_str))
    return float(final_decimal_string)


def word_to_num(number_sentence: str, language: str):
    """
    function to return integer for an input `number_sentence` string
    input: string
    output: int or double or None
    """

    assert language in ['en', 'it']

    number_sentence = number_sentence.replace('-', ' ')
    number_sentence = number_sentence.lower()  # converting input to lowercase

    if number_sentence.isdigit():  # return the number if user enters a number string
        return int(number_sentence)

    split_words = number_sentence.strip().split()  # strip extra spaces and split sentence into words

    clean_numbers = []
    clean_decimal_numbers = []

    # removing and, & etc.
    for word in split_words:
        if word in number_systems[language]:
            clean_numbers.append(word)

    # Error message if the user enters invalid input!
    if len(clean_numbers) == 0:
        raise ValueError("No valid number words found! Please enter a valid number word (eg. two million twenty three thousand and forty nine)")

    # Error if user enters million,billion, thousand or decimal point twice
    if clean_numbers.count('thousand') > 1 or clean_numbers.count('million') > 1 or clean_numbers.count('billion') > 1 or clean_numbers.count('point')> 1:
        raise ValueError("Redundant number word! Please enter a valid number word (eg. two million twenty three thousand and forty nine)")

    # separate decimal part of number (if exists)
    if clean_numbers.count('point') == 1:
        clean_decimal_numbers = clean_numbers[clean_numbers.index('point')+1:]
        clean_numbers = clean_numbers[:clean_numbers.index('point')]

    billion_index = clean_numbers.index('billion') if 'billion' in clean_numbers else -1
    million_index = clean_numbers.index('million') if 'million' in clean_numbers else -1
    thousand_index = clean_numbers.index('thousand') if 'thousand' in clean_numbers else -1

    if (thousand_index > -1 and (thousand_index < million_index or thousand_index < billion_index)) or (million_index>-1 and million_index < billion_index):
        raise ValueError("Malformed number! Please enter a valid number word (eg. two million twenty three thousand and forty nine)")

    total_sum = 0  # storing the number to be returned

    if len(clean_numbers) > 0:
        # hack for now, better way TODO
        if len(clean_numbers) == 1:
                total_sum += number_systems[language][clean_numbers[0]]

        else:
            if billion_index > -1:
                billion_multiplier = number_formation(clean_numbers[0:billion_index])
                total_sum += billion_multiplier * 1000000000

            if million_index > -1:
                if billion_index > -1:
                    million_multiplier = number_formation(clean_numbers[billion_index+1:million_index])
                else:
                    million_multiplier = number_formation(clean_numbers[0:million_index])
                total_sum += million_multiplier * 1000000

            if thousand_index > -1:
                if million_index > -1:
                    thousand_multiplier = number_formation(clean_numbers[million_index+1:thousand_index])
                elif billion_index > -1 and million_index == -1:
                    thousand_multiplier = number_formation(clean_numbers[billion_index+1:thousand_index])
                else:
                    thousand_multiplier = number_formation(clean_numbers[0:thousand_index])
                total_sum += thousand_multiplier * 1000

            if thousand_index > -1 and thousand_index != len(clean_numbers)-1:
                hundreds = number_formation(clean_numbers[thousand_index+1:])
            elif million_index > -1 and million_index != len(clean_numbers)-1:
                hundreds = number_formation(clean_numbers[million_index+1:])
            elif billion_index > -1 and billion_index != len(clean_numbers)-1:
                hundreds = number_formation(clean_numbers[billion_index+1:])
            elif thousand_index == -1 and million_index == -1 and billion_index == -1:
                hundreds = number_formation(clean_numbers)
            else:
                hundreds = 0
            total_sum += hundreds

    # adding decimal part to total_sum (if exists)
    if len(clean_decimal_numbers) > 0:
        decimal_sum = get_decimal_sum(clean_decimal_numbers)
        total_sum += decimal_sum

    return total_sum