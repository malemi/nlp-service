# Scope

A service which provides NLP related tasks, available through a RESTful API.

# Run & Test

Run for test: 
```
cd app
uvicorn main:app --reload --port 7999 --log-level debug
```

```
export HOST=localhost
export PORT=7999
export KEY=jdo238er7fhhssd8sd76
```

Documentazione in localhost:7999/docs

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
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "Hola Carlos, habla Ariana. Llamaba para preguntarte si recibiste mi mensaje",  "language": "es", "entity_types": ["FIRST_NAME_LONG_TEXT"], "day_start_hour": 10, "timezone_str": "Europe/Rome",  "variables": {"BUSINESS_ID": "f1040cce-6a5a-3cf4-9332-a75e82d1e46e",  "NLP_URGENCY_MESSAGE": "faremo il prima possibile", "NLP_HUMANIZED_NOW_IS": "sono le 7:14", "NLP_HUMANIZED_TODAY_IS": "sabato 18 novembre 2023", "NLP_ENTITY_PHONE_NUMBER_NONE_MESSAGE": "No number", "NLP_ENTITY_PHONE_NUMBER_MESSAGE": "Grazie per il numero", "BUSINESS_OPEN": "true" }}' | json_pp
```
 returns _Ariana_ because it is soon _after_ "habla".

```
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "hello John, Mario speaking",  "language": "en", "entity_types": ["FIRST_NAME_LONG_TEXT"], "day_start_hour": 10, "timezone_str": "Europe/Rome",  "variables": {"BUSINESS_ID": "f1040cce-6a5a-3cf4-9332-a75e82d1e46e",  "NLP_URGENCY_MESSAGE": "faremo il prima possibile", "NLP_HUMANIZED_NOW_IS": "sono le 7:14", "NLP_HUMANIZED_TODAY_IS": "sabato 18 novembre 2023", "NLP_ENTITY_PHONE_NUMBER_NONE_MESSAGE": "No number", "NLP_ENTITY_PHONE_NUMBER_MESSAGE": "Grazie per il numero", "BUSINESS_OPEN": "true" }}'
```

returns _Mario_ because it's closer to "speaking"

## Intent

Training data are momentarily on google docs (see settings template). The algorithm computes the probability that there is an intent given the words and bigrams of the query, and the sector.

Note: training sentences are broken so to produce n_grams. The min and cardinality of the n_gram is set in the .ini file.

### Keywords:

"*volevo domani *appuntamento"" produces con min_ngrams=2 ['volevo_domani', 'domani_appuntamento', 'volevo_appuntamento']
"volevo domani *appuntamento"" produces con min_ngrams=2 ['volevo_domani', 'domani_appuntamento', 'appuntamento']

### Short sentences:

During training:

"%pronto" produces  ['%pronto']
"%buongiorno a lei" produces ["%buongiorno a lei"]

During extraction:

"non sono pronto" produces ["non_sono", "sono_pronto", "%non sono pronto"]

## Docker:
```
docker build -t services/nlp-image:v0.1.0 .
docker run --name nlp-container -p 8999:80 services/nlp-image:v0.1.0
```

## Test

```
PORT=7999
HOST=localhost
KEY=jdo238er7fhhssd8sd76
# Check:
curl -X GET  "http://${HOST}:${PORT}/"
```

Name Long Text:

```bash
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "sono pippo e ho dolore",  "language": "it", "entity_types": ["INTENT", "FIRST_NAME_LONG_TEXT"], "day_start_hour": 12 , "timezone_str": "Europe/Rome", "sector": "health",  "variables": {"BUSINESS_ID": "f1040cce-6a5a-3cf4-9332-a75e82d1e46e",  "NLP_URGENCY_MESSAGE": "faremo il prima possibile", "NLP_HUMANIZED_NOW_IS": "sono le 7:14", "NLP_HUMANIZED_TODAY_IS": "sabato 18 novembre 2023", "NLP_ENTITY_PHONE_NUMBER_NONE_MESSAGE": "No number", "NLP_ENTITY_PHONE_NUMBER_MESSAGE": "Grazie per il numero", "BUSINESS_OPEN": "true" }}'
```

```json
{"result":{"HUMANIZED_TODAY":"lunedì 22 gennaio","HUMANIZED_NOW":"ore 9:25","FIRST_NAME":"Pippo","NAME_INDICATOR":"true","INTENT_INTEGRATION_MESSAGE":"Ha richiesto assistenza","INTENT_ANSWER":",","INTENT_1":"assistance_health","ACTION":"","ACTION_INPUT":"\"\"","INTENT_ANSWER_BOOL":"true"},"text":"FIRST_NAME_LONG_TEXT: Name found in long text.  Bayes found no intent.  Embedding extraction worked.  ","score":"1"}```

Non trova nessun nome ma vede che c'è un indicatore:

```
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract" -H 'Content-Type: application/json'  -d '{"text": "sono il dottor alemi",  "language": "it", "entity_types": ["INTENT"], "day_start_hour": 12 , "timezone_str": "Europe/Rome", "sector": "health"}'
```

Usage of opening:

```
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/opening?language=it&datetime=2023-03-19T13:55"  -H 'Content-Type: application/json' -d '{"periods": [{"open": {"day": 0, "time": "13:00"}, "close": {"day": 0, "time": "16:00"}}, {"open": {"day": 0, "time": "20:00"}, "close": {"day": 0, "time": "23:30"}}, {"open": {"day": 2, "time": "19:30"}, "close": {"day": 2, "time": "23:30"}}, {"open": {"day": 3, "time": "19:30"}, "close": {"day": 3, "time": "23:30"}}, {"open": {"day": 4, "time": "19:30"}, "close": {"day": 4, "time": "23:30"}}, {"open": {"day": 5, "time": "19:30"}, "close": {"day": 5, "time": "23:30"}}, {"open": {"day": 6, "time": "19:30"}, "close": {"day": 6, "time": "23:30"}}], "weekday_text": ["lunedì: Chiuso", "martedì: 19:30–23:30", "mercoledì: 19:30–23:30", "giovedì: 19:30–23:30", "venerdì: 19:30–23:30", "sabato: 19:30–23:30", "domenica: 13:00–16:00, 20:00–23:30"]}' | json_pp
```

Result:

```json
{
   "text" : "Open time analysis worked",
   "result" : {
      "OPEN_STATUS_CHANGE_DATETIME" : "2023-03-19T16:00",
      "OPEN_DAY" : "true",
      "OPEN_DATETIME" : "true",
      "HUMANIZED_STATUS_DATETIME" : "domenica 19 marzo alle ore 13:55 siamo aperti ",
      "HUMANIZED_OPENING_HOURS" : "i nostri orari di apertura sono  lunedÃ¬ Chiuso. martedÃ¬, mercoledÃ¬, giovedÃ¬, venerdÃ¬, sabato dalle  ore 19:30  alle  ore 23:30. domenica dalle  ore 13  alle  ore 16  e   dalle  ore 20  alle  ore 23:30, ",
      "HUMANIZED_STATUS_DAY" : "domenica 19 marzo siamo aperti ",
      "HUMANIZED_NEXT_CHANGE_STATUS_DATETIME" : " chiuderemo  alle ore 16. "
   },
   "score" : "1"
}
```

Business open 24/7:

```
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/opening?language=it&datetime=2022-09-24T15:55"  -H 'Content-Type: application/json' -d '{"periods":  [{"open": {"day": 0, "time": "0000"}}], "weekday_text": ["lunedì: Aperto 24 ore su 24", "martedì: Aperto 24 ore su 24", "mercoledì: Aperto 24 ore su 24", "giovedì: Aperto 24 ore su 24", "venerdì: Aperto 24 ore su 24", "sabato: Aperto 24 ore su 24", "domenica: Aperto 24 ore su 24"]  }' | json_pp
```

```json
{
   "score" : "1",
   "text" : "Humanized worked",
   "result" : {
      "OPEN_DATETIME" : "true",
      "HUMANIZED_OPENING_HOURS" : "i nostri orari di apertura sono  lunedÃ¬, martedÃ¬, mercoledÃ¬, giovedÃ¬, venerdÃ¬, sabato, domenica Aperto 24 ore su 24, ",
      "OPEN_DAY" : "true"
   }
}
```

The variable `HUMANIZED_OPENING_HOURS` will be eventually sent to `/extract`, see below.


## Oscar

Ask for something Oscar does not now, if there was no previous iteration producing a OSCAR_CONTEXT:

```bash
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text":"chi era Einstein?","language":"it","entity_types":["OSCAR"],"day_start_hour":12,"timezone_str":"Europe/Rome","sector":"health","variables":{"FINAL_WELCOME_MESSAGE":"","OSCAR_CONVERSATION_ARRAY":"[[\"\",\"Servizi di assistenti digitali MrCall. Buongiorno . Siamo aperti, chiuderemo alle ore 13. , Mi dica.\"],[\"Chi era Napoleone?\",\"\"],[\"\",\"Mi spiace, non ho risposta.\"]]", "HUMANIZED_OPENING_HOURS":"i nostri orari di apertura sono  lunedi, martedi, mercoledi, giovedi, venerdi dalle  ore 10  alle  ore 14  e dalle  ore 15  alle  ore 19. sabato, domenica Chiuso","BUSINESS_ID":"e82961c5-d151-32b1-ae08-e7fb54991f11", "SERVICE_NUMBER": "+390283730593"}}'```

No answer:

```json
{"result":{},"text":"Oscar: No similar question found, and no previous context. ","score":"0"}
```

Ask for an information, e.g. "Quanto costa il servizio"

```bash
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text":"quanto costa il servizio?","language":"it","entity_types":["OSCAR"],"day_start_hour":12,"timezone_str":"Europe/Rome","sector":"health","variables":{"FINAL_WELCOME_MESSAGE":"","OSCAR_CONVERSATION_ARRAY":"[[\"\",\"Servizi di assistenti digitali MrCall. Buongiorno . Siamo aperti, chiuderemo alle ore 13. , Mi dica.\"],[\"Chi era Napoleone?\",\"\"],[\"\",\"Mi spiace, non ho risposta.\"],[\"Chi era Gesù?\",\"\"],[\"\",\"Mi spiace, non ho risposta.\"]]", "HUMANIZED_OPENING_HOURS":"i nostri orari di apertura sono  lunedi, martedi, mercoledi, giovedi, venerdi dalle  ore 10  alle  ore 14  e dalle  ore 15  alle  ore 19. sabato, domenica Chiuso","BUSINESS_ID":"e82961c5-d151-32b1-ae08-e7fb54991f11", "SERVICE_NUMBER": "+390283730593"}}' | json_pp
```

The answer is

```json
{"result":{"OSCAR_CONTEXT":"MRCall ha 3 tipi di abbonamento: Private, Business e Business+. Il Private è pensato per un uso privato e costa 5 euro al mese. Il Business soddisfa la maggior parte delle esigenze e costa 15 euro al mese. Business+ è per le aziende che ricevono una grande quantità di chiamate mensili e necessitano di un assistente altamente configurabile. BusinessPlus costa 25 euro al mese. MrCall avrà presto un piano chiamato Oscar, che sarà in grado di fornire informazioni avanzate in tempo reale. L'abbonamento Private include 15 chiamate gestite, ovvero dove il chiamante lascia un messaggio che viene poi analizzato e trascritto da MrCall. Non è possibile acquistare ulteriori pacchetti di chiamate. Il piano Business include 100 chiamate gestite al mese. È possibile configurare il messaggio di accoglienza, l'invito per aggiungere qualcosa. Sono disponibili add-on per inviare messaggi Whatsapp e SMS a chi chiama. Il piano di abbonamento Business+ permette di avere 300 chiamate gestite, ed ha un livello molto più alto di personalizzazione: potrai decidere tu che risposta a tutte le richieste dei tuoi clienti. Con il piano Business+ è anche disponibile un file online di registro delle chiamate, aggiornato in real-time.. Se utile, puoi usare questa informazione: La data e l'ora di adesso sono giovedì 15 giugno, ore 17:26","OSCAR_PROMPT":"You are a Customer Service Representative answering the phone. Your name is Oscar. You must answer questions asked by customers using exclusively what you find in the CONTEXT below. You must answer as truthfully as possible using only the information provided in CONTEXT. Answer in the same language of the question and put the answer in a variable called OSCAR_ANSWER. The anwer you suggest should never be similar to a previous answer, unless requested. \nThe variable OSCAR_INTENT must be 'no_answer' in the following cases: when you cannot find the information in CONTEXT; when you do not understand what the person say; when there is any vulgarity. \nDo not provide more information than requested by the Customer.  All information in OSCAR_ANSWER must be contained in CONTEXT. The answer must be less than 50 words. If Customer provides first name or surname, put them in the variables OSCAR_FIRST_NAME and OSCAR_SURNAME. \n \nOSCAR_FIRST_NAME:  if you are able to extract the firstname of the customer. \nOSCAR_SURNAME:  if you are able to extract the surname of the customer. \nOSCAR_ANSWER: your answer to customer's request. \nOSCAR_INTENT: one of these: booking_request, booking_reschedule, request_information, request_opening_time, callback, no_answer. \n \nCONTEXT: \n\n MRCall ha 3 tipi di abbonamento: Private, Business e Business+. Il Private è pensato per un uso privato e costa 5 euro al mese. Il Business soddisfa la maggior parte delle esigenze e costa 15 euro al mese. Business+ è per le aziende che ricevono una grande quantità di chiamate mensili e necessitano di un assistente altamente configurabile. BusinessPlus costa 25 euro al mese. MrCall avrà presto un piano chiamato Oscar, che sarà in grado di fornire informazioni avanzate in tempo reale. L'abbonamento Private include 15 chiamate gestite, ovvero dove il chiamante lascia un messaggio che viene poi analizzato e trascritto da MrCall. Non è possibile acquistare ulteriori pacchetti di chiamate. Il piano Business include 100 chiamate gestite al mese. È possibile configurare il messaggio di accoglienza, l'invito per aggiungere qualcosa. Sono disponibili add-on per inviare messaggi Whatsapp e SMS a chi chiama. Il piano di abbonamento Business+ permette di avere 300 chiamate gestite, ed ha un livello molto più alto di personalizzazione: potrai decidere tu che risposta a tutte le richieste dei tuoi clienti. Con il piano Business+ è anche disponibile un file online di registro delle chiamate, aggiornato in real-time.. Se utile, puoi usare questa informazione: La data e l'ora di adesso sono giovedì 15 giugno, ore 17:26\n\n \n Representative: Servizi di assistenti digitali MrCall. Buongiorno . Siamo aperti, chiuderemo alle ore 13. , Mi dica.\n Customer: Chi era Napoleone?\n Representative: Mi spiace, non ho risposta.\n Customer: Chi era Gesù?\n Representative: Mi spiace, non ho risposta.\n Customer: quanto costa il servizio?\n\n Produce a JSON structure with all variables.","OSCAR_FIRST_NAME":"","OSCAR_SURNAME":""},"text":"OSCAR answered. ","score":"1"}
```

If we continue with "puoi ripetere?" Oscar does not find a new context, therefore re-use the old one and use the conversation in the prompt:

```bash
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text":"puoi ripetere?","language":"it","entity_types":["OSCAR"],"day_start_hour":12,"timezone_str":"Europe/Rome","sector":"health","variables":{"FINAL_WELCOME_MESSAGE":"","OSCAR_CONVERSATION_ARRAY":"[[\"\",\"Servizi di assistenti digitali MrCall. Buongiorno . Siamo aperti, chiuderemo alle ore 13. , Mi dica.\"],[\"Quanto costa il servizio\",\"\"],[\"\",\"Ciao! Abbiamo 3 tipi di abbonamento: Private, Business e Business+ Il Private è pensato per un uso privato e costa 5 euro al mese. Il Business soddisfa la maggior parte delle esigenze e costa 15 euro al mese. Business+ è per le aziende che ricevono una grande quantità  di chiamate mensili e necessitano di un assistente altamente configurabile. BusinessPlus costa 25 euro al mese.\"]]", "HUMANIZED_OPENING_HOURS":"i nostri orari di apertura sono  lunedi, martedi, mercoledi, giovedi, venerdi dalle  ore 10  alle  ore 14  e dalle  ore 15  alle  ore 19. sabato, domenica Chiuso","OSCAR_CONTEXT":"MRCall ha 3 tipi di abbonamento: Private, Business e Business+. Il Private è pensato per un uso privato e costa 5 euro al mese. Il Business soddisfa la maggior parte delle esigenze e costa 15 euro al mese. Business+ è per le aziende che ricevono una grande quantità di chiamate mensili e necessitano di un assistente altamente configurabile. BusinessPlus costa 25 euro al mese. MrCall avrà presto un piano chiamato Oscar, che sarà in grado di fornire informazioni avanzate in tempo reale. Abbonamento Private include 15 chiamate gestite, ovvero dove il chiamante lascia un messaggio che viene poi analizzato e trascritto da MrCall. Non è possibile acquistare ulteriori pacchetti di chiamate. Il piano Business include 100 chiamate gestite al mese. È possibile configurare il messaggio di accoglienza, invito per aggiungere qualcosa. Sono disponibili add-on per inviare messaggi Whatsapp e SMS a chi chiama. Il piano di abbonamento Business+ permette di avere 300 chiamate gestite, ed ha un livello molto più alto di personalizzazione: potrai decidere tu che risposta a tutte le richieste dei tuoi clienti. Con il piano Business+ è anche disponibile un file online di registro delle chiamate, aggiornato in real-time. Se utile, puoi usare questa informazione: La data e ora di adesso sono giovedì 8 giugno, ore 10:59","BUSINESS_ID":"e82961c5-d151-32b1-ae08-e7fb54991f11", "SERVICE_NUMBER": "+390283730593"}}' | json_pp
```

Correct prompt:

```
{
   "result" : {
      "OSCAR_PROMPT" : "You are a Customer Service Representative answering the phone. Your name is Oscar. You must answer questions asked by customers using exclusively what you find in the CONTEXT below. You must answer as truthfully as possible using only the information provided in CONTEXT. Answer in the same language of the question and put the answer in a variable called OSCAR_ANSWER. The anwer you suggest should never be similar to a previous answer, unless requested. \nThe variable OSCAR_INTENT must be 'no_answer' in the following cases: when you cannot find the information in CONTEXT; when you do not understand what the person say; when there is any vulgarity. \nDo not provide more information than requested by the Customer.  All information in OSCAR_ANSWER must be contained in CONTEXT. The answer must be less than 50 words. If Customer provides first name or surname, put them in the variables OSCAR_FIRST_NAME and OSCAR_SURNAME. \n \nOSCAR_FIRST_NAME:  if you are able to extract the firstname of the customer. \nOSCAR_SURNAME:  if you are able to extract the surname of the customer. \nOSCAR_ANSWER: your answer to customer's request. \nOSCAR_INTENT: one of these: booking_request, booking_reschedule, request_information, request_opening_time, callback, no_answer. \n \nCONTEXT: \n\n MRCall ha 3 tipi di abbonamento: Private, Business e Business+. Il Private Ã¨ pensato per un uso privato e costa 5 euro al mese. Il Business soddisfa la maggior parte delle esigenze e costa 15 euro al mese. Business+ Ã¨ per le aziende che ricevono una grande quantitÃ  di chiamate mensili e necessitano di un assistente altamente configurabile. BusinessPlus costa 25 euro al mese. MrCall avrÃ  presto un piano chiamato Oscar, che sarÃ  in grado di fornire informazioni avanzate in tempo reale. Abbonamento Private include 15 chiamate gestite, ovvero dove il chiamante lascia un messaggio che viene poi analizzato e trascritto da MrCall. Non Ã¨ possibile acquistare ulteriori pacchetti di chiamate. Il piano Business include 100 chiamate gestite al mese. Ã possibile configurare il messaggio di accoglienza, invito per aggiungere qualcosa. Sono disponibili add-on per inviare messaggi Whatsapp e SMS a chi chiama. Il piano di abbonamento Business+ permette di avere 300 chiamate gestite, ed ha un livello molto piÃ¹ alto di personalizzazione: potrai decidere tu che risposta a tutte le richieste dei tuoi clienti. Con il piano Business+ Ã¨ anche disponibile un file online di registro delle chiamate, aggiornato in real-time. Se utile, puoi usare questa informazione: La data e ora di adesso sono giovedÃ¬ 8 giugno, ore 10:59\n\n \n Representative: Servizi di assistenti digitali MrCall. Buongiorno . Siamo aperti, chiuderemo alle ore 13. , Mi dica.\n Customer: Quanto costa il servizio\n Representative: Ciao! Abbiamo 3 tipi di abbonamento: Private, Business e Business+ Il Private Ã¨ pensato per un uso privato e costa 5 euro al mese. Il Business soddisfa la maggior parte delle esigenze e costa 15 euro al mese. Business+ Ã¨ per le aziende che ricevono una grande quantitÃ   di chiamate mensili e necessitano di un assistente altamente configurabile. BusinessPlus costa 25 euro al mese.\n\n Customer: puoi ripetere?\n\n Produce a JSON structure with all variables.",
      "OSCAR_CONTEXT" : "MRCall ha 3 tipi di abbonamento: Private, Business e Business+. Il Private Ã¨ pensato per un uso privato e costa 5 euro al mese. Il Business soddisfa la maggior parte delle esigenze e costa 15 euro al mese. Business+ Ã¨ per le aziende che ricevono una grande quantitÃ  di chiamate mensili e necessitano di un assistente altamente configurabile. BusinessPlus costa 25 euro al mese. MrCall avrÃ  presto un piano chiamato Oscar, che sarÃ  in grado di fornire informazioni avanzate in tempo reale. Abbonamento Private include 15 chiamate gestite, ovvero dove il chiamante lascia un messaggio che viene poi analizzato e trascritto da MrCall. Non Ã¨ possibile acquistare ulteriori pacchetti di chiamate. Il piano Business include 100 chiamate gestite al mese. Ã possibile configurare il messaggio di accoglienza, invito per aggiungere qualcosa. Sono disponibili add-on per inviare messaggi Whatsapp e SMS a chi chiama. Il piano di abbonamento Business+ permette di avere 300 chiamate gestite, ed ha un livello molto piÃ¹ alto di personalizzazione: potrai decidere tu che risposta a tutte le richieste dei tuoi clienti. Con il piano Business+ Ã¨ anche disponibile un file online di registro delle chiamate, aggiornato in real-time. Se utile, puoi usare questa informazione: La data e ora di adesso sono giovedÃ¬ 8 giugno, ore 10:59",
      "OSCAR_SURNAME" : "",
      "OSCAR_FIRST_NAME" : ""
   },
   "text" : "OSCAR answered. ",
   "score" : "1"
}
```

Or we can change subject, asking about assistance:

```
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text":"come contatto assistenza clienti?","language":"it","entity_types":["OSCAR"],"day_start_hour":12,"timezone_str":"Europe/Rome","sector":"health","variables":{"FINAL_WELCOME_MESSAGE":"","OSCAR_CONVERSATION_ARRAY":"[[\"\",\"Servizi di assistenti digitali MrCall. Buongiorno . Siamo aperti, chiuderemo alle ore 13. , Mi dica.\"],[\"Quanto costa il servizio\",\"\"],[\"\",\"Ciao! Abbiamo 3 tipi di abbonamento: Private, Business e Business+ Il Private è pensato per un uso privato e costa 5 euro al mese. Il Business soddisfa la maggior parte delle esigenze e costa 15 euro al mese. Business+ è per le aziende che ricevono una grande quantità  di chiamate mensili e necessitano di un assistente altamente configurabile. BusinessPlus costa 25 euro al mese.\"]]", "HUMANIZED_OPENING_HOURS":"i nostri orari di apertura sono  lunedi, martedi, mercoledi, giovedi, venerdi dalle  ore 10  alle  ore 14  e dalle  ore 15  alle  ore 19. sabato, domenica Chiuso","OSCAR_CONTEXT":"MRCall ha 3 tipi di abbonamento: Private, Business e Business+. Il Private è pensato per un uso privato e costa 5 euro al mese. Il Business soddisfa la maggior parte delle esigenze e costa 15 euro al mese. Business+ è per le aziende che ricevono una grande quantità di chiamate mensili e necessitano di un assistente altamente configurabile. BusinessPlus costa 25 euro al mese. MrCall avrà presto un piano chiamato Oscar, che sarà in grado di fornire informazioni avanzate in tempo reale. Abbonamento Private include 15 chiamate gestite, ovvero dove il chiamante lascia un messaggio che viene poi analizzato e trascritto da MrCall. Non è possibile acquistare ulteriori pacchetti di chiamate. Il piano Business include 100 chiamate gestite al mese. È possibile configurare il messaggio di accoglienza, invito per aggiungere qualcosa. Sono disponibili add-on per inviare messaggi Whatsapp e SMS a chi chiama. Il piano di abbonamento Business+ permette di avere 300 chiamate gestite, ed ha un livello molto più alto di personalizzazione: potrai decidere tu che risposta a tutte le richieste dei tuoi clienti. Con il piano Business+ è anche disponibile un file online di registro delle chiamate, aggiornato in real-time. Se utile, puoi usare questa informazione: La data e ora di adesso sono giovedì 8 giugno, ore 10:59","BUSINESS_ID":"e82961c5-d151-32b1-ae08-e7fb54991f11", "SERVICE_NUMBER": "+390283730593"}}' | json_pp
```

which gives:

```json
{
   "score" : "1",
   "text" : "OSCAR answered. ",
   "result" : {
      "OSCAR_CONTEXT" : "Per contattare l'assistenza clienti, puoi scrivere una mail a support@mrcall.ai o chiamare lo 02 124 12 88 06. Se utile, puoi usare questa informazione: La data e l'ora di adesso sono giovedÃ¬ 15 giugno, ore 17:32",
      "OSCAR_SURNAME" : "",
      "OSCAR_FIRST_NAME" : "",
      "OSCAR_PROMPT" : "You are a Customer Service Representative answering the phone. Your name is Oscar. You must answer questions asked by customers using exclusively what you find in the CONTEXT below. You must answer as truthfully as possible using only the information provided in CONTEXT. Answer in the same language of the question and put the answer in a variable called OSCAR_ANSWER. The anwer you suggest should never be similar to a previous answer, unless requested. \nThe variable OSCAR_INTENT must be 'no_answer' in the following cases: when you cannot find the information in CONTEXT; when you do not understand what the person say; when there is any vulgarity. \nDo not provide more information than requested by the Customer.  All information in OSCAR_ANSWER must be contained in CONTEXT. The answer must be less than 50 words. If Customer provides first name or surname, put them in the variables OSCAR_FIRST_NAME and OSCAR_SURNAME. \n \nOSCAR_FIRST_NAME:  if you are able to extract the firstname of the customer. \nOSCAR_SURNAME:  if you are able to extract the surname of the customer. \nOSCAR_ANSWER: your answer to customer's request. \nOSCAR_INTENT: one of these: booking_request, booking_reschedule, request_information, request_opening_time, callback, no_answer. \n \nCONTEXT: \n\n Per contattare l'assistenza clienti, puoi scrivere una mail a support@mrcall.ai o chiamare lo 02 124 12 88 06. Se utile, puoi usare questa informazione: La data e l'ora di adesso sono giovedÃ¬ 15 giugno, ore 17:32\n\n \n Representative: Servizi di assistenti digitali MrCall. Buongiorno . Siamo aperti, chiuderemo alle ore 13. , Mi dica.\n Customer: Quanto costa il servizio\n Representative: Ciao! Abbiamo 3 tipi di abbonamento: Private, Business e Business+ Il Private Ã¨ pensato per un uso privato e costa 5 euro al mese. Il Business soddisfa la maggior parte delle esigenze e costa 15 euro al mese. Business+ Ã¨ per le aziende che ricevono una grande quantitÃ   di chiamate mensili e necessitano di un assistente altamente configurabile. BusinessPlus costa 25 euro al mese.\n Customer: come contatto assistenza clienti?\n\n Produce a JSON structure with all variables."
   }
}
```

because Oscar checks if the question is in a different context. As it is, it gives an answer related to the new question.


### Intent:

```
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "quando siete aperti",  "language": "it", "entity_types": ["INTENT"], "day_start_hour": 12 , "timezone_str": "Europe/Rome", "sector": "health", "variables": {"HUMANIZED_OPENING_HOURS": "I nostri orari di apertura sono  lunedì, martedì, mercoledì, giovedì, venerdì dalle  ore 10  alle  ore 14  e   dalle  ore 15  alle  ore 19. sabato, domenica Chiuso"}}' | json_pp
```

Result:

```json
{
   "score" : "1",
   "result" : {
      "INTENT_INTEGRATION_MESSAGE" : "ha chiamato per sapere gli orari di apertura , inoltre sembra voler informazioni sul suo appuntamento",
      "INTENT_2" : "appointment_forgotten",
      "INTENT_ANSWER" : ", i nostri orari di apertura sono  lunedì, martedì, mercoledì, giovedì, venerdì dalle  ore 10  alle  ore 14  e   dalle  ore 15  alle  ore 19. sabato, domenica Chiuso  , inoltre riferirò riguardo al suo appuntamento",
      "INTENT_1" : "opening_time"
   },
   "text" : "Extraction of entities worked"
}
```

# Phone Number


```bash
curl -X POST -H "key: ${KEY}" "http://${HOST}:${PORT}/extract"  -H 'Content-Type: application/json' -d '{"text": "il mio numero è 348 0727055 ",  "language": "it", "entity_types": ["PHONE_NUMBER"], "day_start_hour": 12 , "timezone_str": "Europe/Rome", "sector": "health", "country_alpha2": "it"}'
```

```json
{"result":{"EXTRACTED_PHONE_NUMBER":"+393480727052","EXTRACTED_PHONE_NUMBER_TYPE":"mobile"},"text":"Phone number found with it.","score":"1"}
```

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

