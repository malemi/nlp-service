# Scope

A service which provides NLP related tasks, available through a RESTful API.

# Run & Test

Run for test: `uvicorn main:app --reload` (in app)


Docker:
```
tag=0.1.2
docker build -t ner-image:${tag} .
docker run --name ner-container -p 8999:80 ner-image:${tag}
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
