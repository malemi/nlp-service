# Scope

A service which provides NLP related tasks, available through a RESTful API.

# Run & Test

Run for test: `uvicorn main:app --reload` (in app)


## Guess time when not given

"Domani sera"  is seen as "tomorrow between Extractor.day[0]:Extractor.day[1] for the next Extractor.day[2] minutes".
"Domani pomeriggio" same thing, but Extractor.afternoon[0] etc.

If you don't want a time to be decided (e.g. "Domani" is too generic, and you want to ask after that "Domani a che ora?") just initiate the Extractor with guess_time = False (default)

Docker:
```
docker build -t services/nlp-image:v0.1.0 .
docker run --name nlp-container -p 8999:80 services/nlp-image:v0.1.0
```

Test:
```
cd app
pytest --capture=no
```

eg

```
PORT=8000
HOST=localhost
KEY=simple_key
# Check:
curl -X GET -H "key: ${KEY}" "http://${HOST}:${PORT}/"

curl -X GET -H "key: ${KEY}" "http://${HOST}:${PORT}/extract/" -d '{"text": "domani a questora",  "language": "it", "entity_types": ["DATETIME"]}'
```

# Credits

[https://github.com/tiangolo/uvicorn-gunicorn-fastapi-docker](Uvicorn)
[https://github.com/scrapinghub/dateparser](DateParser)
[https://github.com/crsmithdev/arrow](Arrow)
