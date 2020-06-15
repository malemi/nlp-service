# Scope

A service which provides NLP related tasks, available through a RESTful API.

# Run & Test

Run for test: `uvicorn main:app --reload` (in app)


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
curl -X GET -H "key: pippo" localhost:8000/extract/ -d '{"text": "domani a questora",  "language": "it", "entity_types": ["DATETIME"]}'
```

# Credits

[https://github.com/tiangolo/uvicorn-gunicorn-fastapi-docker](Uvicorn)
[https://github.com/scrapinghub/dateparser](DateParser)
[https://github.com/crsmithdev/arrow](Arrow)
