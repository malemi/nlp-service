import json
import logging
import time
from json import JSONDecodeError
from os import path
from typing import Dict, Optional
import codecs
import csv
import io
import requests
import uvicorn
from decouple import RepositoryIni, Config
from fastapi import FastAPI, Body, Query, Security, HTTPException, Depends
from fastapi.security import APIKeyHeader
from pydantic import BaseModel, Field
from humps.camel import case
import numpy as np
import openai
import pandas as pd
import pickle
import hashlib

from nlp.extractor import Extractor
from utils.humanize_arrow import check_business_open, humanize_opening_hours
from utils.llm_functions import compute_openai_doc_embeddings, get_openai_embedding

api_key = APIKeyHeader(name="key")

INI_FILE = './resources/settings.ini'
assert path.exists(INI_FILE), f"{INI_FILE} does not exist"

config = Config(RepositoryIni(INI_FILE))

if config(option='DEBUG', cast=bool, default=False):
    print("log DEBUG")
    logger_level = logging.DEBUG
else:
    logger_level = logging.INFO


# Filter out / from logging
class EndpointFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return record.getMessage().find("/") == -1


logging.getLogger("uvicorn.access").addFilter(EndpointFilter())

logger = logging.getLogger('Main')
logger.addFilter(EndpointFilter())
logger.setLevel(logger_level)
ch = logging.StreamHandler()
ch.setLevel(logging.DEBUG)
formatter = logging.Formatter('%(levelname)s:   %(message)s   -    %(asctime)s')
ch.setFormatter(formatter)
logger.addHandler(ch)

secret_key = config(option='API_KEY', cast=str)
host = config(option='HOST', cast=str)
port = config(option='PORT', cast=str)
name_file_prefix = config(option='NAME_FILE_PREFIX', cast=str)
supported_languages = json.loads(config(option='SUPPORTED_LANGUAGES', cast=str))
use_cached_data = config(option='USE_CACHED_DATA', cast=bool)
data_dir = config(option='DATA_DIR', cast=str)
# bayes_training_urls = json.loads(config(option='BAYES_TRAINING_DATA', cast=str))
smart_intent_data_training_urls = json.loads(config(option='SMART_INTENT_TRAINING_DATA', cast=str))
allowed_sectors_url = config(option='ALLOWED_SECTORS', cast=str)
max_ngrams = config(option='MAX_NGRAMS', cast=int)
min_ngrams = config(option='MIN_NGRAMS', cast=int)
probability_threshold = config(option='PROBABILITY_THRESHOLD', cast=float)
oscar_enabled = config(option='OSCAR_ENABLED', cast=bool)
oscar_instructions_url = config(option='OSCAR_INSTRUCTIONS_URL', cast=str)
oscar_use_openai_completion = config(option='OSCAR_USE_OPENAI_COMPLETION', cast=bool)
use_oscar_qa_cached = config(option='USE_OSCAR_QA_CACHED', cast=bool)
use_oscar_instructions_cached = config(option='USE_OSCAR_INSTRUCTIONS_CACHED', cast=bool)
openai.api_key = config(option='OPENAI_KEY', cast=str)
oscar_qa_id_url = json.loads(config(option='OSCAR_QA', cast=str))
completions_model = config(option='COMPLETIONS_MODEL', cast=str)
embedding_model = config(option='EMBEDDING_MODEL', cast=str)
encoding_name = config(option='ENCODING_NAME', cast=str)
embedding_threshold = config(option='EMBEDDING_THRESHOLD', cast=float)
word_windows_width = config(option='WORD_WINDOWS_WIDTH', cast=int)
word_windows_step = config(option='WORD_WINDOWS_STEP', cast=int)

intent_training_data = {}

"""
for the extraction with embeddings, we use a format that allows me to numpy.vstack embedding vectors with the BASE vectors when searching.
If one of these matches, the intent in the output will be "oscar".
{
    "it": [
            {
                "embedding": numpy.array([embedding11]),
                "sentence": "come configuro?",
                "intent_type": "__EMBEDDINGS__",
                "answer": "Puoi configurare il sistema in modo che mister coll risponda solo in certe occasioni, per esempio quando...",
                "intent_name": "configure",
                "intent_id": "123",
                "business_id": "123;345"
            },
            {
                "embedding": numpy.array([embedding21]),
                "sentence": "aiuto configurazione",
                "intent_type": "__EMBEDDINGS__",
                "answer": "Puoi configurare il sistema in modo che mister coll risponda solo in certe occasioni, per esempio quando...",
                "intent_name": "configure",
                "intent_id": "123"
            },
            {
                "embedding": numpy.array([embedding21]),
                "sentence": "Quanto costa MrCall?"
                "intent_type": "",  # business_id
                "answer":  "La soluzione MrCall costa poco...",
                "intent_name": "mrcall_pricing",
                "intent_id": "123134"                
                ...            
            }
            ...
        ]
}
"""

intent_data = {}  # ha sostituito smart_intent_training_data e smart_oscar_training_data
allowed_sectors = {}
oscar_instructions = None
oscar_qa_df_dict: Dict[str, pd.DataFrame] = {}
oscar_questions_embeddings_dict: Dict[str, dict[(str, str), np.array]] = {}
oscar_answers_embeddings_dict: Dict[str, dict[(str, str), np.array]] = {}

if not use_cached_data:
    logger.info("Downloading bayes training data.")
    # Bayes training data:
    # for language, url in bayes_training_urls.items():
    #     intent_training_data[language] = {}
    #     req = requests.get(url)
    #     url_content = req.content
    #     csv_readr = list(csv.DictReader(io.StringIO(codecs.decode(url_content, 'utf-8'))))
    #     for row in csv_readr:
    #         if len(row["sentence"]) > 0:
    #             intent_training_data[language].setdefault(row["intent"], []).append(row["sentence"])

    # with open(file=data_dir + '/cached_intent_training_data.json', mode='w') as f:
    #     json.dump(intent_training_data, f)

    # Embedding training data. NB all answers etc are here
    try:
        with open(file=data_dir + '/cached_intent_data.pickle', mode='rb') as f:
            cached_intent_data = pickle.load(f)
    except FileNotFoundError:
        logger.info(f"cached_intent_data.pickle not found, building training data from scratch")
        cached_intent_data = None

    logger.info("Downloading embeddings training data.")
    for language, url in smart_intent_data_training_urls.items():
        if language not in supported_languages:
            continue
        if cached_intent_data is not None:
            try:
                old_df = cached_intent_data[language]
            except KeyError:
                old_df = pd.DataFrame()
        else:
            old_df = pd.DataFrame()
        intent_data[language] = pd.DataFrame()
        req = requests.get(url)
        url_content = req.content
        csv_readr = list(csv.DictReader(io.StringIO(codecs.decode(url_content, 'utf-8'))))
        for row in csv_readr:
            # print(row)
            business_ids = row["business_id"]
            extraction_type = row['extraction_type']
            row_hash = hashlib.md5(str(sorted(row.items())).encode()).hexdigest()
            if len(row["sentences"].strip()) > 0:
                sentences = [s.strip() for s in row["sentences"].strip().strip(";").split(";")]
            else:
                sentences = ''
            intent_id = row["intent_id"]
            intent_name = row["intent_name"]
            try:
                integration_message = json.loads(row["intent_integration_message"])
            except JSONDecodeError:
                logger.error(f"Error reading intent_integration_message ({language}, {intent_id}): {row['intent_integration_message']}")
                integration_message = {}
                time.sleep(1)
            try:
                answer = json.loads(row["answer"])
            except JSONDecodeError:
                logger.error(f"Error reading answer ({language}, {intent_id}): {row['answer']}")
                answer = {}
                time.sleep(1)
            try:
                intent_action_dict = json.loads(row["intent_action_dict"])
            except JSONDecodeError:
                logger.error(f"Error reading intent_action_dict ({language}, {intent_id}): {row['intent_action_dict']}")
                intent_action_dict = {}
                time.sleep(1)
                # Get eventually cached data
            if not old_df.empty:
                if not old_df[old_df["intent_id"] == intent_id].empty:
                    if old_df[old_df["intent_id"] == intent_id].iloc[0]["row_hash"] == row_hash:
                        intent_data[language] = pd.concat([intent_data[language],
                                                           old_df[old_df["intent_id"] == intent_id]],
                                                          ignore_index=True
                                                          )
                        logger.info(f"Adding cached training data for intent {intent_id} ({language})")
                        continue
                    else:
                        logger.info(f"No cached data for intent {intent_id}")
                else:
                    logger.info(f"ID {intent_id} is new")

            if extraction_type == "__EMBEDDINGS__":
                if len(sentences) == 0:
                    logger.error(f"Found EMBEDDINGS intent without sentences. ID {intent_id}, name: {intent_name}")
                    continue
                logger.info(f"Asking embeddings for intent ID {intent_id} ({language})")
                try:
                    embeddings_data = openai.Embedding.create(input=sentences, model=embedding_model)
                except Exception as e:
                    logger.error(f"OpenAI Embedding failed: {e}.\nSentences: {sentences}")
                    continue
                logger.info(f"Received embeddings for intent ID {intent_id}")

                for i, e in enumerate(embeddings_data["data"]):
                    if len(sentences[i]) == 0:
                        logger.error(f"Found sentence with length 0 for intent ID {intent_id}, name: {intent_name}")
                        continue
                    if business_ids is None:
                        intent_data[language] = pd.concat([
                            intent_data[language],
                            pd.DataFrame([{
                                "embedding": e['embedding'],
                                "extraction_type": extraction_type,
                                "sentence": sentences[i],
                                "business_id": "",
                                "intent_id": intent_id,
                                "intent_name": intent_name,
                                "integration_message": integration_message,
                                "answer": answer,
                                "intent_action_dict": intent_action_dict,
                                "row_hash": row_hash}])
                        ], ignore_index=True)
                    else:
                        for business_id in business_ids.split(";"):
                            intent_data[language] = pd.concat([
                                intent_data[language],
                                pd.DataFrame([{
                                    "embedding": e['embedding'],
                                    "extraction_type": extraction_type,
                                    "sentence": sentences[i],
                                    "business_id": business_id.strip(),
                                    "intent_id": intent_id,
                                    "intent_name": intent_name,
                                    "integration_message": integration_message,
                                    "answer": answer,
                                    "intent_action_dict": intent_action_dict,
                                    "row_hash": row_hash}])
                            ], ignore_index=True)
            elif extraction_type == "__BAYES__":
                if len(sentences) == 0:
                    logger.error(f"Found BAYES intent without sentences. ID {intent_id}, name: {intent_name}")
                    continue
                for sentence in sentences:
                    if len(sentence) == 0:
                        logger.error(f"Found sentence with length 0 for intent ID {intent_id}, name: {intent_name}")
                        continue
                    if business_ids is None:
                        intent_data[language] = pd.concat([
                            intent_data[language],
                            pd.DataFrame([{
                                "embedding": None,
                                "extraction_type": extraction_type,
                                "sentence": sentence,
                                "business_id": "",
                                "intent_id": intent_id,
                                "intent_name": intent_name,
                                "integration_message": integration_message,
                                "answer": answer,
                                "intent_action_dict": intent_action_dict,
                                "row_hash": row_hash}])
                        ], ignore_index=True)
                    else:
                        for business_id in business_ids.split(";"):
                            intent_data[language] = pd.concat([
                                intent_data[language],
                                pd.DataFrame([{
                                    "embedding": None,
                                    "extraction_type": extraction_type,
                                    "sentence": sentence,
                                    "business_id": business_id.strip(),
                                    "intent_id": intent_id,
                                    "intent_name": intent_name,
                                    "integration_message": integration_message,
                                    "answer": answer,
                                    "intent_action_dict": intent_action_dict,
                                    "row_hash": row_hash}])
                            ], ignore_index=True)
            else:
                if business_ids is None:
                    intent_data[language] = pd.concat([
                        intent_data[language],
                        pd.DataFrame([{
                            "embedding": None,
                            "extraction_type": extraction_type,
                            "sentence": "",
                            "business_id": None,
                            "intent_id": intent_id,
                            "intent_name": intent_name,
                            "integration_message": integration_message,
                            "answer": answer,
                            "intent_action_dict": intent_action_dict,
                            "row_hash": row_hash}])
                    ], ignore_index=True)
                else:
                    for business_id in business_ids.split(";"):
                        intent_data[language] = pd.concat([
                            intent_data[language],
                            pd.DataFrame([{
                                "embedding": None,
                                "extraction_type": extraction_type,
                                "sentence": "",
                                "business_id": business_id.strip(),
                                "intent_id": intent_id,
                                "intent_name": intent_name,
                                "integration_message": integration_message,
                                "answer": answer,
                                "intent_action_dict": intent_action_dict,
                                "row_hash": row_hash}])
                        ], ignore_index=True)

    with open(file=data_dir + '/cached_intent_data.pickle', mode='wb') as f:
        pickle.dump(intent_data, f)

    # allowed intents
    req = requests.get(allowed_sectors_url)
    url_content = req.content
    csv_readr = list(csv.DictReader(io.StringIO(codecs.decode(url_content, 'utf-8'))))
    for row in csv_readr:
        allowed_sectors[row["intent"]] = json.loads(row["allowed_sectors"])

    with open(file=data_dir + '/cached_allowed_sectors.json', mode='w') as f:
        json.dump(allowed_sectors, f)

else:
    logger.info("Using cached training data.")
    # with open(file=data_dir + '/cached_intent_training_data.json', mode='r') as f:
    #     intent_training_data = json.load(f)
    # DELETE with open(file=data_dir + '/cached_embedding_training_data.pickle', mode='rb') as f:
    # DELETE     intent_data = pickle.load(f)
    # DELETE with open(file=data_dir + '/cached_intent_answer.json', mode='r') as f:
    # DELETE     intent_answer = json.load(fp=f)
    # DELETE with open(file=data_dir + '/cached_intent_integration_message.json', mode='r') as f:
    # DELETE     intent_integration_message = json.load(fp=f)
    with open(file=data_dir + '/cached_allowed_sectors.json', mode='r') as f:
        allowed_sectors = json.load(fp=f)

if oscar_enabled:
    if not use_oscar_instructions_cached:
        logger.info("Downloading OSCAR instructions")
        try:
            req = requests.get(oscar_instructions_url)
            url_content = req.content
            csv_readr = list(csv.DictReader(io.StringIO(codecs.decode(url_content, 'utf-8'))))
            oscar_instructions = csv_readr[0]['instructions']
            with open(file=data_dir + '/cached_oscar_instructions.pickle', mode='wb') as f:
                pickle.dump(oscar_instructions, f)
        except:
            logger.error(f"Oscar: instructions file {oscar_instructions_url} wrong or not reachable.")
    else:
        with open(file=data_dir + '/cached_oscar_instructions.pickle', mode='rb') as f:
            oscar_instructions = pickle.load(file=f)
    if not use_oscar_qa_cached:
        # oscar qa
        for user_id, oscar_qa_url in oscar_qa_id_url.items():
            try:
                logger.info("Downloading Q&A")
                req = requests.get(oscar_qa_url)
                url_content = req.content
                csv_readr = list(csv.DictReader(io.StringIO(codecs.decode(url_content, 'utf-8'))))
                qa_list = []
                for qa in csv_readr:
                    for q in qa['question'].split(";"):
                        qa_list.append({'question': q, 'answer': qa['answer']})

                oscar_qa_df_dict[user_id] = pd.DataFrame(qa_list)
                with open(file=data_dir + '/cached_oscar_qa_df_dict.pickle', mode='wb') as f:
                    pickle.dump(oscar_qa_df_dict, f)

                logger.info("Question embeddings")
                oscar_questions_embeddings_dict[user_id] = compute_openai_doc_embeddings(df=oscar_qa_df_dict[user_id],
                                                                                         field='question',
                                                                                         embedding_model=embedding_model)
                with open(file=data_dir + '/cached_oscar_questions_embeddings_dict.pickle', mode='wb') as f:
                    pickle.dump(oscar_questions_embeddings_dict, f)

                # logger.info("Answers embeddings")
                # oscar_answers_embeddings_dict[user_id] = compute_openai_doc_embeddings(df=oscar_qa_df_dict[user_id],
                #                                                                          field='answer',
                #                                                                          embedding_model=embedding_model)
                # with open(file=data_dir + '/oscar_answers_embeddings_dict.pickle', mode='wb') as f:
                #     pickle.dump(oscar_questions_embeddings_dict, f)

            except IndexError:
                logger.error(f"Oscar: info for user {user_id} not found")
    else: # read cached
        # questions_embeddings: dict[(str, str), np.array],
        # qa_df: pd.DataFrame,

        with open(file=data_dir + '/cached_oscar_qa_df_dict.pickle', mode='rb') as f:
            oscar_qa_df_dict = pickle.load(file=f)
        with open(file=data_dir + '/cached_oscar_questions_embeddings_dict.pickle', mode='rb') as f:
            oscar_questions_embeddings_dict = pickle.load(file=f)
        # with open(file=data_dir + '/oscar_answers_embeddings_dict.pickle', mode='rb') as f:
        #     oscar_answers_embeddings_dict = pickle.load(file=f)


extractor = Extractor(
    logger_level=logger_level,
    supported_languages=supported_languages,
    name_file_prefix=name_file_prefix,
    min_ngrams=min_ngrams,
    max_ngrams=max_ngrams,
    probability_threshold=probability_threshold,
    training_data=intent_data,
    allowed_sectors=allowed_sectors,
    oscar_qa_df_dict=oscar_qa_df_dict,
    oscar_questions_embeddings_dict=oscar_questions_embeddings_dict,
    oscar_use_openai_completion=oscar_use_openai_completion,
    oscar_instructions=oscar_instructions,
    completions_model=completions_model,
    embedding_model=embedding_model,
    embedding_threshold=embedding_threshold,
    word_windows_width=word_windows_width,
    word_windows_step=word_windows_step,
    bayes_pattern_matching=True
)

app = FastAPI()


def is_authorized(oauth_header: str = Security(api_key)):
    token = Token(key=oauth_header, is_valid=oauth_header == secret_key)
    return token


class CamelModel(BaseModel):
    class Config:
        alias_generator = case
        allow_population_by_field_name = True


class Token(BaseModel):
    key: str
    is_valid: bool


class ResponseDict(CamelModel):
    result: Optional[Dict]
    text: str
    score: str


class NlpRequest(CamelModel):
    """
    All "time" tuples are: (start hour, start minutes, range in minutes).
    If range==0 there is no time in output.
    """
    text: str = Field(..., description="Text to be analyzed",
                      examples=["Mi chiamo Anna voglio prenotare un tavolo per due persone domani alle 7 di sera"])
    language: str = Field(..., description="Language",
                          examples=["it"])
    country_alpha2: str = Field(None, description="Country Alpha-2 code. NB This is not the language (e.g. UK is GB)",
                                examples=["GB"])
    entity_types: tuple = Field(None, description="Entities to be extracted",
                                examples=[("FIRST_NAME", "FIRST_NAME_LONG_TEXT", "URGENCY", "DATETIME", "TIME")])
    variables: dict = Field(None, description="Variables from the decision table",
                            examples=[{"HUMANIZED_OPENING_HOURS": "Siamo aperti dal lunedì al venerdì dalle 9 alle 18."}])
    detect_language: bool = Field(False)
    day_start_hour: int = Field(11, description="Anything before day_start_hour:day_start_minutes is evening.")
    day_start_minutes: int = Field(0, description="Anything before day_start_hour:day_start_minutes is evening.")
    day_timerange: int = Field(0, description="When someone says 'tomorrow' or 'today' set that as time range.")
    morning: tuple = Field((9, 0, 4*60), description="Starts at [0]:[1] and lasts [2] minutes. If [2]==0 then time won't be extracted.",
                           examples=[(11, 0, 0)])
    lunch: tuple = Field((12, 30, 2.5*60), description="Starts at [0]:[1] and lasts [2] minutes. If [2]==0 then time won't be extracted.",
                         examples=[(11, 0, 0)])
    afternoon: tuple = Field((15, 0, 4*60), description="Starts at [0]:[1] and lasts [2] minutes. If [2]==0 then time won't be extracted.",
                             examples=[(11, 0, 0)])
    evening: tuple = Field((19, 30, 4*60), description="Starts at [0]:[1] and lasts [2] minutes. If [2]==0 then time won't be extracted.",
                           examples=[(11, 0, 0)])
    night: tuple = Field((21, 0, 3*60), description="Starts at [0]:[1] and lasts [2] minutes. If [2]==0 then time won't be extracted.",
                         examples=[(11, 0, 0)])
    am_pm: str = Field("", description="Should the time be considered forcefully AM, PM or guess it (empty)",
                       examples=["AM"])
    extract_time_timerange: int = Field(10, description="When we extract time, the assigned time range (eg 'at five thirty' => (5,30,30) ie 5:30-6:00)")
    produce_calendar_links: bool = Field(True, description="Produce GOOGLE_CALENDAR_LINK, MS365_CALENDAR_LINK, OUTLOOK_CALENDAR_LINK")
    timezone_str: str = Field(description="Time zone.")
    sector: str = Field(None, description="Sector of the business receiving the call (for INTENT extraction). If unknown, only intents related to the business are extracted.")
    needed_intents: list = Field(None, description="Alternative to sector. Give directly the needed intents.")


class OpeningRequest(CamelModel):
    periods: list = Field(None, description="Format is google_maps_results['result']['opening_hours']['periods']")
    weekday_text: list = Field(None, description="Format is google_maps_results['result']['opening_hours']['weekday_text']")

@app.get("/")
def read_root():
    return {"service": "on"}


@app.post("/extract")
def extract_entities(request: NlpRequest = Body(...,
                                                examples=[{"text": "Mi chiamo Anna voglio prenotare un tavolo per due persone domani alle 7 di sera",
                                                           "language": "it",
                                                           "country_alpha2": "GB",
                                                           "variables": {"HUMANIZED_OPENING_HOURS": "I nostri orari sono dalle 9 alle 17, dal lunedì al venerdì."},
                                                           "entityTypes": ["FIRST_NAME", "DATETIME", "TIME", "PEOPLE_NUMBER", "INTENT"],
                                                           "dayStartHour": 11,
                                                           "timezoneStr": "CET",
                                                           "sector": "health"
                                                           }]),
                     auth: Token = Depends(is_authorized)) -> ResponseDict:
    """
    Extract entities. Parameters can be inserted, eg day: (11, 0, 0) means that day starts at 11am
    --ie in any sentence like "tomorrow at X", X will be considered PM if < 11:00 (first and second item
    in the tuple). The 3rd element (0) is the "time_range". If > 0 indicates how long the period lasts.
    Therefore "tomorrow morning" means from 9:00 to 9:00+240 minutes. If == 0 means that it is not
    considered good for indicating time, therefore the exact time is asked: "Tomorrow" just set the day,
    which has time_range=0, then the bot should ask for the time. If we set "evening: (21, 0, 0)", it means
    "Tomorrow evening" should trigger the question "At what time?".

    entity_types can also be:

    "entity_types": ["FIRST_NAME,DATETIME,TIME,PEOPLE_NUMBER"]

    """
    if not auth.is_valid:
        logger.error(f"Unauthorized token: {auth.key}")
        raise HTTPException(status_code=403, detail="Unauthorized")
    logger.info(f"request.variables: {json.dumps(request.variables)}")
    logger.info(f"request: {request.text}")

    # Atoms have problems with lists...
    if len(request.entity_types) == 1:
        entity_types = tuple(request.entity_types[0].split(","))
    else:
        entity_types = tuple(request.entity_types)

    if "OSCAR" in entity_types and oscar_enabled is False:
        return ResponseDict(score="0", text="Oscar is not enabled in the INI file.")

    language = request.language[:2]

    if language not in supported_languages:
        return ResponseDict(score="0", text=f"Language {language} not supported. ")

    extraction = extractor.extract_entities(q=request.text,
                                            timezone_str=request.timezone_str,
                                            language=language,
                                            country_alpha2=request.country_alpha2,
                                            entity_types=entity_types,
                                            detect_language=request.detect_language,
                                            day_start_hour=request.day_start_hour,
                                            day_start_minutes=request.day_start_minutes,
                                            day_timerange=request.day_timerange,
                                            produce_calendar_links=request.produce_calendar_links,
                                            sector=request.sector,
                                            variables=request.variables
                                            )

    logger.info(f"nlp result: {extraction}")
    if extraction["score"] != "0":
        return ResponseDict(score="1", result=extraction["result"], text=extraction["text"])
    else:
        return ResponseDict(score="0", result=extraction.get("result", ""), text=extraction["text"])


@app.post("/opening")
def opening(request: OpeningRequest = Body(...,
                                           examples=[{"periods": [{"close": {"day": 1, "time": "1400"}, "open": {"day": 1, "time": "1000"}},{"close": {"day": 1, "time": "1900"}, "open": {"day": 1, "time": "1500"}}, {"close": {"day": 2, "time": "1400"}, "open": {"day": 2, "time": "1000"}}, {"close": {"day": 2, "time": "1900"}, "open": {"day": 2, "time": "1500"}}, {"close": {"day": 3, "time": "1400"}, "open": {"day": 3, "time": "1000"}}, {"close": {"day": 3, "time": "1900"}, "open": {"day": 3, "time": "1500"}}, {"close": {"day": 4, "time": "1400"}, "open": {"day": 4, "time": "1000"}}, {"close": {"day": 4, "time": "1900"}, "open": {"day": 4, "time": "1500"}}, {"close": {"day": 5, "time": "1400"}, "open": {"day": 5, "time": "1000"}}, {"close": {"day": 5, "time": "1900"}, "open": {"day": 5, "time": "1500"}}], "weekdayText": ["lunedì: 10:00–14:00, 15:00–19:00", "martedì: 10:00–14:00, 15:00–19:00", "mercoledì: 10:00–14:00, 15:00–19:00", "giovedì: 10:00–14:00, 15:00–19:00", "venerdì: 10:00–14:00, 15:00–19:00", "sabato: Chiuso", "domenica: Chiuso"]}]
                                           ),
            humanize: bool = Query(True, description="Humanize if closed, change status and opening hours"),
            timezoneStr: str = Query("Europe/Rome", description="Timezone (for Is open now?)."),
            language: str = Query(None, description="Language, for humanize.", examples=["it"]),
            datetime: str = Query(None, description="Date and time when we want to know if it's open or closed. None means now.", examples=["2022-08-29T15:55"]),
            daystart: str = Query("0400", description="Until when 'tomorrow very early' is considered 'today very late'. If a club closes at 2am the humanizer will say 'Tonight at 2am' and not 'Tomorrow at 2am'."),
            auth: Token = Depends(is_authorized)) -> ResponseDict:

    """
    Accept the google_opening_hours dictionary, with indication of the language, and produce strings which
    humanize the opening time
    :return:
    """
    """
    eg google opening hours:
        {"periods": [{"close": {"day": 1, "time": "0030"}, "open": {"day": 0, "time": "1000"}}, {"close": {"day": 2, "time": "0030"}, "open": {"day": 1, "time": "1000"}}, {"close": {"day": 3, "time": "0030"}, "open": {"day": 2, "time": "1000"}}, {"close": {"day": 4, "time": "0030"}, "open": {"day": 3, "time": "1000"}}, {"close": {"day": 5, "time": "0030"}, "open": {"day": 4, "time": "1000"}}, {"close": {"day": 6, "time": "0030"}, "open": {"day": 5, "time": "1000"}}, {"close": {"day": 0, "time": "0030"}, "open": {"day": 6, "time": "1000"}}], 
        "weekday_text": ["lunedì: 10:00–14:00, 15:00–19:00", "martedì: 10:00–14:00, 15:00–19:00", "mercoledì: 10:00–14:00, 15:00–19:00", "giovedì: 10:00–14:00, 15:00–19:00", "venerdì: 10:00–14:00, 15:00–19:00", "sabato: Chiuso", "domenica: Chiuso"]}
    """
    result = {}

    if not auth.is_valid:
        logger.error(f"Unauthorized token: {auth.key}")
        raise HTTPException(status_code=403, detail="Unauthorized")
    logger.debug(f"request: {request}")
    logger.debug(f"humanize: {humanize}, timezoneStr: {timezoneStr}, language: {language}, daystart: {daystart} ")
    language = language[:2]

    if humanize and language is None:
        logger.error("/opening: humanize needs a language")
        raise HTTPException(status_code=400, detail="Humanize needs a language")

    if request.periods is not None and len(request.periods) > 0:
        biz_open = check_business_open(periods=request.periods,
                                       language=language,
                                       humanize=humanize,
                                       timezone=timezoneStr,
                                       logger=logger,
                                       datetime_str=datetime,
                                       hhmm_day_start=daystart
                                       )
        if biz_open is None:
            return ResponseDict(score="0", text="Could not understand if open or closed")
        else:
            result = biz_open["result"]

    if humanize and request.weekday_text is not None and len(request.weekday_text) > 0:
        hoh = humanize_opening_hours(weekday_text=request.weekday_text,
                                     language=language)
        if hoh is not None:
            result["HUMANIZED_OPENING_HOURS"] = hoh

    if len(result) > 0:
        return ResponseDict(score="1", result=result, text="Open time analysis worked")
    else:
        return ResponseDict(score="0", text="Open time analysis did not work")


if __name__ == "__main__":
    uvicorn.run(app, host=host, port=int(port))

