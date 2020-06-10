#! /usr/bin/env bash

echo "Installing requirements"
pip3 install -r requirements.txt
python -m spacy download it_core_news_sm