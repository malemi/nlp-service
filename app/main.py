from fastapi import FastAPI, Body, Security, HTTPException, Depends
from pydantic import BaseModel, Field
from nlp.extractor import Extractor
import logging
from fastapi.security import APIKeyHeader
from decouple import RepositoryIni, Config, config
from os import path


api_key = APIKeyHeader(name="key")

logging.basicConfig(level=logging.DEBUG)

INI_FILE = './resources/settings.ini'
if path.exists(INI_FILE):
    config = Config(RepositoryIni(INI_FILE))

secret_key = config('API_KEY')

extractor = Extractor(timezone_str="Europe/Rome")

app = FastAPI()


def is_authorized(oauth_header: str = Security(api_key)):
    token = Token(key=oauth_header, is_valid=oauth_header == secret_key)
    return token


class Token(BaseModel):
    key: str
    is_valid: bool


class NerRequest(BaseModel):
    """
    All "time" tuples are: (start hour, start minutes, range in minutes).
    If range==0 there is no time in output.
    """
    text: str = Field(..., description="Text to be analyzed",
                      example="Mi chiamo Anna voglio prenotare un tavolo per due persone domani alle 7 di sera")
    language: str = Field(..., description="Language",
                          example="it")
    entity_types: tuple = Field(None, description="Entities to be extracted",
                                example=("FIRST_NAME", "DATETIME", "TIME"))
    day: tuple = Field((11, 0, 0), description="Starts at [0]:[1] and lasts [2] minutes. If [2]==0 then time won't be extracted.",
                       example=(11, 0, 0))
    morning: tuple = Field((9, 0, 4*60), description="Starts at [0]:[1] and lasts [2] minutes. If [2]==0 then time won't be extracted.",
                           example=(11, 0, 0))
    lunch: tuple = Field((12, 30, 2.5*60), description="Starts at [0]:[1] and lasts [2] minutes. If [2]==0 then time won't be extracted.",
                         example=(11, 0, 0))
    afternoon: tuple = Field((15, 0, 4*60), description="Starts at [0]:[1] and lasts [2] minutes. If [2]==0 then time won't be extracted.",
                             example=(11, 0, 0))
    evening: tuple = Field((19, 30, 4*60), description="Starts at [0]:[1] and lasts [2] minutes. If [2]==0 then time won't be extracted.",
                           example=(11, 0, 0))
    night: tuple = Field((21, 0, 3*60), description="Starts at [0]:[1] and lasts [2] minutes. If [2]==0 then time won't be extracted.",
                         example=(11, 0, 0))
    extract_time_timerange: int = Field(30, description="When we extract time, the assigned time range (eg 'at five thirty' => (5,30,30) ie 5:30-6:00)")



@app.get("/")
def read_root():
    return {"service": "on"}


@app.get("/extract/")  # post because it changes variables
def extract_entities(request: NerRequest = Body(...,
                                                example={"text": "Mi chiamo Anna voglio prenotare un tavolo per due \
                                                                  persone domani alle 7 di sera",
                                                         "language": "en",
                                                         "entity_types": ["FIRST_NAME", "DATETIME", "TIME"],
                                                         "day": (11, 0, 0),
                                                         "morning": (9, 0, 240)
                                                         }),
                     auth: Token = Depends(is_authorized)):
    """
    Extract entities.

    """

    if not auth.is_valid:
        logging.error(f"Unauthorized token: {auth.key}")
        raise HTTPException(status_code=403, detail="Unauthorized")
    logging.debug(f"request.text: {request.text}")
    result = extractor.extract_entities(q=request.text,
                                        language=request.language,
                                        entity_types=tuple(request.entity_types))

    logging.info(f"nlp result: {result}")
    if result is not None:
        return {"score": "1", **result}
    else:
        return {"score": "0"}
