import codecs
from os import path
from decouple import RepositoryIni, Config
import io
import requests
import csv
import sys
import pandas as pd
import pickle
from utils.llm_functions import compute_openai_doc_embeddings

INI_FILE = './resources/settings.ini'
assert path.exists(INI_FILE), f"{INI_FILE} does not exist"

config = Config(RepositoryIni(INI_FILE))
embedding_model = config(option='EMBEDDING_MODEL', cast=str)


def csv_to_dict(csv_file):
    reader = csv.DictReader(csv_file)
    result = []
    for row in reader:
        result.append(dict(row))
    return result


def download_csv_from_google_spreadsheet(url):
    google_sheet_id = url.split('/')[-2]
    sheet_name = url.split('/')[-1]
    url = f'https://docs.google.com/spreadsheets/d/{google_sheet_id}/gviz/tq?tqx=out:csv&sheet={sheet_name}'
    print(f"url: {url}")
    response = requests.get(url)
    response.raise_for_status()
    return response.content


def main(url, biz_name=None):
    if biz_name is None:
        biz_name = ""
    else:
        biz_name = "_" + biz_name
    csv_file = download_csv_from_google_spreadsheet(url)
    csv_readr = list(csv.DictReader(io.StringIO(codecs.decode(csv_file, 'utf-8'))))
    qa_list = []
    for qa in csv_readr:
        for q in qa['question'].split(";"):
            qa_list.append({'question': q, 'answer': qa['answer']})
    oscar_qa_df = pd.DataFrame(qa_list)

    print("Q&A")
    with open(file='./data/oscar_qa' + biz_name + '.pickle', mode='wb') as f:
        pickle.dump(oscar_qa_df, f)

    print("Questions embeddings")
    questions_embeddings = compute_openai_doc_embeddings(df=oscar_qa_df,
                                                         field='question',
                                                         embedding_model=embedding_model)

    with open(file='./data/questions_embeddings' + biz_name + '.pickle', mode='wb') as f:
        pickle.dump(questions_embeddings, f)


if __name__ == "__main__":

    if len(sys.argv) == 3:
        main(sys.argv[1], sys.argv[2])
    elif len(sys.argv) == 2:
        main(sys.argv[1])
    else:
        print("Please provide a Google Spreadsheet URL as an argument")
