import json
import os
from json import JSONDecodeError
from typing import Optional
import requests
import openai
from loguru import logger

import arrow

openai.organization = "org-Kn4A1FhFClFvYqVT3EDNychN"
openai.api_key = os.getenv("OPENAI_API_KEY")

#gpt_model = "gpt-4-0613"
gpt_model = "gpt-3.5-turbo-0613"

# Set appointment date and time and store to file
def book_appointment(date: str, time: str, confirmed: Optional[bool] = False):
    """Save appointment_datetime in readable format to file"""
    appointment_datetime = "{}T{}".format(date, time)
    if confirmed:
        with open("appointment.txt", "w") as f:
            f.write(appointment_datetime)
    appointment_info = {
        "appointment_datetime": appointment_datetime,
        "confirmed": confirmed,
    }
    return json.dumps(appointment_info)


def humanize_date(date: str):
    logger.debug(f"called humanize_date with date {date}")
    mydate = arrow.get(date)
    while mydate < arrow.now():
        mydate = mydate.shift(years = 1)
    return f"{mydate.format('dddd', locale='en')}  {mydate.day} {mydate.format('MMMM', locale='en')} {mydate.year}"


def call_gpt_completion(messages, model, functions=None,
                        function_call=None,
                        temperature=0.75,
                        max_token=None
                        ) -> dict:
    """
    example of "result":
    {'id': 'chatcmpl-89wyRJ45bsyptXLodWPo9HiB1IRpi',
     'object': 'chat.completion',
     'created': 1697382339,
     'model': 'gpt-4-0613',
     'choices': [{'index': 0,
       'message': {
            'role': 'assistant',
            'content': 'Sure, the first available day is Monday 16 October 2023. Would that day work for you?'
             },
       'finish_reason': 'stop'}],
     'usage': {'prompt_tokens': 568, 'completion_tokens': 22, 'total_tokens': 590}}

    :return: {"text": "All right", "result": Optional[dict]}
    """
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + openai.api_key,
    }

    json_data = {"model": model, "messages": messages,
                 "temperature": temperature, "max_tokens": max_token }
    if functions is not None:
        json_data.update({"functions": functions})
        if function_call is not None:
            json_data.update({"function_call": function_call})
    if max_token is not None:
        json_data.update({"max_token": max_token})

    logger.debug(f"Calling GPT:\n{messages}\n")
    try:
        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers=headers,
            json=json_data,
        )
        if response.status_code == 200:
            logger.debug(f"Here is the 200 response: {response.json()}")
            return {"text": "call_gpt OK", "result": response.json()}
        else:
            logger.debug(f"Here is the 400 response: {response.json()}")
            return {"text": response.json().get("error", {}).get("message", "GPT did not work."),
                    "result": None}

    except Exception as e:
        logger.debug("call_gpt exception")
        return {"text": f"Exception: {e}", "result": None}


# Step 1: send the conversation and available functions to GPT
today_humanized = f"{arrow.now().format('dddd', locale='en')}  {arrow.now().day} {arrow.now().format('MMMM', locale='en')}"
time_humanized = f"{arrow.now().format('HH:mm')}"

humanized_opening_hours = "Normally, our opening hours are Monday, Tuesday, Wednesday, Thursday from 9:00 AM to 1:00 PM and from 2:00 PM to 6:00 PM. Friday from 9:00 AM to 1:00 PM and from 2:00 PM to 5:00 PM. Saturday, Sunday Closed. "

if gpt_model == "gpt-4-0613":
    opening_exceptions = "the whole month of october. "
    closing_exceptions = "15 november"
else:
    opening_exceptions = ""
    closing_exceptions = ""

if len(opening_exceptions) > 0:
    humanized_opening_hours += "Note that exceptionally we are open: " + opening_exceptions
if len(closing_exceptions) > 0:
    humanized_opening_hours += "Note that exceptionally we are closed: " + closing_exceptions

days_in_future = 7


def produce_opening_time_info(humanized_opening_hours: str,
                              days_in_future: int = 14) -> dict:

    possible_dates = dict([(f"{arrow.now().shift(days=i).format('dddd', locale='en')}  {arrow.now().shift(days=i).day} {arrow.now().shift(days=i).format('MMMM', locale='en')} {arrow.now().shift(days=i).year}", "00:00-13:59;14:00-23:59") for i in range(0, days_in_future)])

    SYSTEM_CONTENT_JSON_CREATION = f"""
    You are an assistant which analyze data in JSON format and transform then following the instruction provided as natural language sentences. You provide result exclusively in JSON format.
     
    The values in this dictionary represent opening times of a business for each day in the keys:
    ```
    date_times = {json.dumps(possible_dates)}
    ```
    """

    messages = [
        {"role": "system", "content": SYSTEM_CONTENT_JSON_CREATION},
        {"role": "user", "content": f"""Considering that today is {today_humanized}, {time_humanized}, update the [date_times] dictionary according to this description of my business' opening hours  {humanized_opening_hours}. All days must be in the dictionary, if the business is closed on a day, the value for that day must be 'closed'. Output must be just the JSON, no comments."""}
    ]
    gpt_result = call_gpt_completion(messages=messages,
                                     model=gpt_model,
                                     temperature=0.8)
    if gpt_result.get("result") is not None:
        content = gpt_result.get("result")["choices"][0]["message"]
        try:
            opening_time = "{" + content["content"].split("{")[1].split("}")[-2] + "}"
            opening_time = opening_time.replace("\n","")
            try:
                json.loads(opening_time)
                result = {"text": "JSON Produced", "json": True, "result": opening_time}
            except JSONDecodeError:
                result = {"text": "No JSON, but similar", "json": False, "result": opening_time}
        except:
            opening_time = content.get("content", humanized_opening_hours)
            result = {"text": "No JSON at all", "json": False, "result": opening_time}
    else:
        result = {"text": f"Problems with GPT: {gpt_result['text']}", "result": None}
    logger.debug(f"Opening time: {result}")
    return result


def main():

    call_iterator = 0
    opening_times_result = produce_opening_time_info(humanized_opening_hours=humanized_opening_hours,
                                                     days_in_future=days_in_future)
    if opening_times_result["result"] is None:
        exit("Could not create opening times string")

    opening_times = opening_times_result["result"]

    SYSTEM_CONTENT_BOOKING = f"""
You are an AGENT. Today is {today_humanized}, {time_humanized}. USER wants to book an appointment at [date] and [time].  I provide you with a JSON with  availabilities for the next {days_in_future} days. Help the CUSTOMER booking an appointment according to the availabilities.

1. In your first message, tell the user the first available day and ask if that day is fine
2. If yes, ask for time
3. If not, propose another date
4. When you agree on a [date] and [time] for the appointment, ask the user for confirmation
5. If the user confirm the [date] and [time], *PLEASE* call the function book_appointment and say "Thank you for booking an appointment with us".
6. Do not make questions outside the instructions provided. If CUSTOMER changes topic, say "Sorry, I can only book appointments. If you want to restart, say start, if you want to exit, say exit." 

Availabilities:  
```
{opening_times}.
```
"""
    TRIGGER = "Hi, I would like to book an appointment."
    messages = [
        {"role": "system", "content": SYSTEM_CONTENT_BOOKING},
        {"role": "user", "content": TRIGGER}
    ]
    functions = [
        {
            "name": "book_appointment",
            "description": "Book appointment at the given date and time",
            "parameters": {
                "type": "object",
                "properties": {
                    "date": {
                        "type": "string",
                        "format": "date",
                        "description": "The date as string, e.g. 2023-05-21",
                    },
                    "time": {
                        "type": "string",
                        "format": "time",
                        "description": "The time of the day as string, e.g. 17:30:00",
                    },
                    "confirmed": {
                        "type": "boolean",
                        "description": "True when the user confirmed date and time",
                    }
                },
                "required": ["date", "time"],
            },
        }
    ]

    # First question from Assistant.
    gpt_result = call_gpt_completion(messages=messages,
                                     model=gpt_model,
                                     temperature=0.8)
    if gpt_result.get("result") is None:
        exit(f"GPT call failed at first: {gpt_result['text']}")
    call_iterator += 1
    response_message_content = gpt_result["result"]["choices"][0]["message"]["content"]
    response_message_role = gpt_result["result"]["choices"][0]["message"]["role"]
    init_output = f"({call_iterator}) {response_message_role.upper()}: {response_message_content}"

    init_messages = messages.copy()
    init_messages.append(
        {
            "role": response_message_role,
            "content": response_message_content
        }
    )
    init_response_message_content = response_message_content
    init_response_message_role = response_message_role
    print(init_output)

    while call_iterator < 20:
        logger.debug(f"Start the LOOP.")
        function_call_value = "auto"
        functions_input = functions

        if response_message_content is not None:
            logger.debug(f"APPENDING: 'role': {response_message_role}, 'content': {response_message_content}")
            messages.append(
                {
                    "role": response_message_role,
                    "content": response_message_content
                }
            )
            logger.debug("Functions accepted")
            functions_input = functions
            function_call_value = "auto"
            user_input = input("USER: ")
            if user_input.lower() == "start":
                messages = init_messages
                response_message_content = init_response_message_content
                response_message_role = init_response_message_role
                print(init_output)
                continue
            if user_input.lower() == "stop":
                print("\nASSISTANT: Goodbye")
                break

            messages.append(
                {
                    "role": "user",
                    "content": user_input
                }
            )

        gpt_result = call_gpt_completion(messages=messages,
                                         model=gpt_model,
                                         temperature=0.8,
                                         functions=functions_input,
                                         function_call=function_call_value)

        if gpt_result.get("result") is None:
            exit(f"GPT call failed at first: {gpt_result['text']}")

        response_message = gpt_result["result"]["choices"][0]["message"]
        response_message_content = gpt_result["result"]["choices"][0]["message"]["content"]
        response_message_role = gpt_result["result"]["choices"][0]["message"]["role"]

        if response_message.get("function_call") is not None:
            available_functions = {
                "book_appointment": book_appointment
            }

            function_name = response_message["function_call"]["name"]
            # GPT allucinates on function_name...
            logger.debug(f"function_name: {function_name}, {available_functions.keys()}")
            if function_name in available_functions.keys():
                logger.debug(f"function_name {function_name} accepted")
                function_args = json.loads(response_message["function_call"]["arguments"])

                if function_name == "book_appointment" and function_args.get("confirmed") and function_args.get("time") is not None and function_args.get("date") is not None:

                    function_to_call = available_functions.get(function_name)
                    function_response = function_to_call(
                        date=function_args.get("date"),
                        time=function_args.get("time"),
                        confirmed=function_args.get("confirmed"),
                    )

                    print(f"({call_iterator}) ASSISTANT: Booking confirmed: {function_response}. Goodbye!")
                    exit()

        if response_message.get("content") is None:
            continue
        else:
            LANG_AM_LISTENING = " I am listening"
            if "?" not in response_message_content[-2:] and response_message_content[-len(LANG_AM_LISTENING):] != LANG_AM_LISTENING:
                response_message_content += " I am listening"
            print("{}: {}".format(response_message_role.upper(), response_message_content))
            continue


if __name__ == '__main__':
    main()
