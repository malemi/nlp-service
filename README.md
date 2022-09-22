#TODO

DONE problemi quando si mettono n-grammi lunghi (cfr se_avevate_tempo_per, ha p>1)
* estrazione numeri telefono (Paola)
* estrazione mail

# Scope

A service which provides NLP related tasks, available through a RESTful API.

# Run & Test

Run for test: 
```
cd app
uvicorn main:app --reload --port 8999 --log-level debug
```

In a REPL (ipython), remember to set logging: `logging.getLogger().setLevel(logging.WARNING);`

## Guess time when not given

"Domani sera"  is seen as "tomorrow between Extractor.day[0]:Extractor.day[1] for the next Extractor.day[2] minutes".
"Domani pomeriggio" same thing, but Extractor.afternoon[0] etc.

If you don't want a time to be decided (e.g. "Domani" is too generic, and you want to ask after that "Domani a che ora?") just initiate the Extractor with guess_time = False (default)

## Name extraction

It can be performed with `"entity_types": ["FIRST_NAME_LONG_TEXT"]` or `"entity_types": ["FIRST_NAME"]`.

`FIRST_NAME` is greedy. It has a huge list of names, of all languages, and should be used to extract names after the question "What's your name?"

`FIRST_NAME_LONG_TEXT` extracts only names "typical" of the language (there are 4 dataset at the moment: it, en, es, fr, see below for the sources), and only if the name is close to an identifier, in the right order, e.g. 

```
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -d '{"text": "Hola Carlos, habla Ariana. Llamaba para preguntarte si recibiste mi mensaje",  "language": "es", "entity_types": ["FIRST_NAME_LONG_TEXT"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp
```
 returns _Ariana_ because it is soon _after_ "habla".

```
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -d '{"text": "hello John, Mario speaking",  "language": "en", "entity_types": ["FIRST_NAME_LONG_TEXT"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}'
```

returns _Mario_ because it's closer to "speaking"

## Intent

Training data are in a json file (see settings.ini). The structure is:
```json
{
  "language": {
    "intent":
    [
      [
        "__sector__",
        "example"
      ]
    ]     
  }
}
```

The algorithm computes the probability that there is an intent given the words and bigrams of the query, and the sector.

If sector=`__training__`, then the example phrase does not influence the probability of an intent given a sector. 
Therefore if we have an example like "voglio essere richiamato" for a health operator, we can insert this sentence with 
`intent=callback` and `sector=__health__`, plus we can add "voglio essere richiamata" with the same intent and `sector=__training__`.  

## Docker:
```
docker build -t services/nlp-image:v0.1.0 .
docker run --name nlp-container -p 8999:80 services/nlp-image:v0.1.0
```

## Test

```
PORT=7999
HOST=localhost
KEY=simple_key
# Check:
curl -X GET  "http://${HOST}:${PORT}/"
```

Name Long Text:
```bash
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "sono pippo e ho dolore",  "language": "it", "entity_types": ["INTENT"], "day_start_hour": 12 , "timezone_str": "Europe/Rome", "sector": "health"}'
```

```json
{"score":"1","result":{"NAME_INDICATOR":"true","FIRST_NAME":"Pippo","INTENT_1":"name_understood","INTENT_INTEGRATION_MESSAGE":"mi ha gentilmente comunicato il suo nome, che spero aver capito bene","INTENT_ANSWER":", spero di non aver sbagliato il suo nome, nel caso la prossima volta me lo ridica"},"text":"Extraction of entities worked"}
```

Non trova nessun nome ma vede che c'è un indicatore:

```
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -H 'Content-Type: application/json'  -d '{"text": "sono il dottor alemi",  "language": "it", "entity_types": ["INTENT"], "day_start_hour": 12 , "timezone_str": "Europe/Rome", "sector": "health"}'



Intent:
```bash
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "Buonasera mi chiamo leoni Loretta sono una vostra cliente sono in attesa di fare un impianto per per 4 molare che devo togliere però mi è saltata via una violazione da parte di quelli che devo togliere e non ho ancora l appuntamento qualcuno seri problemi di cuore all ospedale non vuole chiamare per venire a fare la terza la terza otturazione rosticciana chiedere l intervento il mio numero è 329 31 51 934 Grazie",  "language": "it", "entity_types": ["INTENT"], "day_start_hour": 12 , "timezone_str": "Europe/Rome", "sector": "health"}'
```

`DEBUG: Probabilities: {'callback': 1.0, 'opening_time': 0.0714285714285714}, threshold: 0.3`

```json
{'result':
    {'NAME_INDICATOR': 'true',
    'FIRST_NAME': 'Loretta',
    'INTENT_1': 'callback',
    'INTENT_INTEGRATION_MESSAGE': 'mi ha chiesto se puoi richiamare , inoltre mi ha comunicato il suo nome, spero di averlo capito bene', 'INTENT_ANSWER': ', riferirò che vuol essere richiamata , e grazie per avermi comunicato il suo nome, se fosse errato la prossima volta me lo ridica dicendo, mi chiamo, e poi il nome corretto', 'INTENT_2': 'name_understood'},
 'text': 'Extraction of entities worked'}
 ```


```bash
q="Buonasera sono cosetta Ho appena effettuato un ordine on-line però vorrei la consegna a domicilio gentilmente se posso essere richiamata che lascio l'indirizzo 349 56 88 182 Grazie buonasera"
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -H 'Content-Type: application/json'  -d "{\"text\": \"$q\",  \"language\": \"it\", \"entity_types\": [\"INTENT\"],  \"timezone_str\": \"Europe/Rome\", \"sector\": \"firm\"}" | json_pp
```

```json
{
   "score" : "1",
   "result" : {
      "INTENT_2" : "name_understood",
      "INTENT_INTEGRATION_MESSAGE" : "mi ha chiesto se puoi richiamare , inoltre mi ha comunicato il suo nome, spero di averlo capito bene",
      "INTENT_1" : "callback",
      "FIRST_NAME" : "Cosetta",
      "INTENT_ANSWER" : ", riferirÃ² che vuol essere richiamata , e grazie per avermi comunicato il suo nome, se fosse errato la prossima volta me lo ridica dicendo, mi chiamo, e poi il nome corretto",
      "NAME_INDICATOR" : "true"
   },
   "text" : "Extraction of entities worked"
}```


Uso di `day_start_hour`:
```bash
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "domani alle 11:30",  "language": "it", "entity_types": ["DATETIME"], "day_start_hour": 12 , "timezone_str": "Europe/Rome"}'
```
```json
{"score":"1","result":{"DATETIME":"2021-03-20T23:30:18+01:00","JUST_DATE":"2021-03-20","JUST_TIME":"23:30","TO_TIME":"00:00","TIME_RANGE_MINUTES":"30","HUMANIZED_DATETIME":"alle ore 23  e 30  del giorno sabato 20 marzo","HUMANIZED_JUST_TIME":"alle ore 23  e 30","HUMANIZED_JUST_DATE":"il giorno sabato 20 marzo"},"text":"It worked"}
```

```bash
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "domani alle 11:30",  "language": "it", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp
```
```json
{"score":"1","result":{"DATETIME":"2021-03-20T11:30:59+01:00","JUST_DATE":"2021-03-20","JUST_TIME":"11:30","TO_TIME":"12:00","TIME_RANGE_MINUTES":"30","HUMANIZED_DATETIME":"alle ore 11  e 30  del giorno 20 marzo","HUMANIZED_JUST_TIME":"alle ore 11  e 30","HUMANIZED_JUST_DATE":"il giorno sabato 20 marzo"},"text":"It worked"}
```

```bash
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "venerdì prossimo alle 19 e 30", "language": "it", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "martedì 16 novembre alle 19 e 30", "language": "it", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "venerdì settimana prossima alle 19 e 30", "language": "it", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "mercoledì della settimana prossima alle 19 e 30", "language": "it", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "dopodomani alle 7", "language": "it", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "tra 20 giorni", "language": "it", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "tra 7 minuti", "language": "it", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "tra 2 ore", "language": "it", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "adesso", "language": "it", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "il prima possibile", "language": "it", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp
```

English
```bash
curl -X POST  -H 'Content-Type: application/json' -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -d '{"text": "know", "language": "en", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp

curl -X POST  -H 'Content-Type: application/json' -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -d '{"text": "now", "language": "en", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp

curl -X POST  -H 'Content-Type: application/json' -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -d '{"text": "tomorrow at 10 am", "language": "en", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp

curl -X POST  -H 'Content-Type: application/json' -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -d '{"text": "tomorrow at 10", "language": "en", "entity_types": ["DATETIME"], "day_start_hour": 11, "timezone_str": "Europe/Rome"}' | json_pp

curl -X POST  -H 'Content-Type: application/json' -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -d '{"text": "tomorrow 5 pm", "language": "en", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp

curl -X POST  -H 'Content-Type: application/json' -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -d '{"text": "tomorrow 5 30", "language": "en", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp

curl -X POST  -H 'Content-Type: application/json' -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -d '{"text": "in 5 minutes", "language": "en", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp

curl -X POST  -H 'Content-Type: application/json' -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -d '{"text": "in 5 days", "language": "en", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp

# vvvvvvvvv deve essere SEMPRE 21 se le 9 sono passate
curl -X POST  -H 'Content-Type: application/json' -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -d '{"text": "today at 9", "language": "en", "entity_types": ["DATETIME"], "day_start_hour": 8, "timezone_str": "Europe/Rome"}' | json_pp

curl -X POST  -H 'Content-Type: application/json' -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -d '{"text": "mañana  por la mañana", "language": "es", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp

curl -X POST  -H 'Content-Type: application/json' -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -d '{"text": "mañana  a las 7 de la mañana", "language": "es", "entity_types": ["DATETIME"], "day_start_hour": 10, "timezone_str": "Europe/Rome"}' | json_pp

```


# Credits

[https://github.com/tiangolo/uvicorn-gunicorn-fastapi-docker](Uvicorn)
[https://github.com/scrapinghub/dateparser](DateParser)
[https://github.com/crsmithdev/arrow](Arrow)
[https://data.world/axtscz/spanish-first-name](Spanish first names)
[https://data.world/axtscz/italian-first-names](Italian first names)
[https://data.world/alexandra/baby-names#](English first names)
[https://data.world/edubaschool/listeprenoms/workspace/file?filename=liste_des_prenoms.json](French first names)

