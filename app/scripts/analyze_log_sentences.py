import sys
sys.path.append('../')
import requests
import csv
import io
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
import numpy as np
import json

import openai
import os
from utils.llm_functions import produce_windows, call_gpt_completion
from decouple import RepositoryIni, Config

INI_FILE = '../resources/settings.ini'
assert os.path.exists(INI_FILE), f"{INI_FILE} does not exist"

config = Config(RepositoryIni(INI_FILE))

embedding_model = config(option='EMBEDDING_MODEL', cast=str)
completion_model = config(option='COMPLETIONS_MODEL', cast=str)
encoding_name = config(option='ENCODING_NAME', cast=str)
embedding_threshold = config(option='EMBEDDING_THRESHOLD', cast=float)
word_windows_width = 12  # config(option='WORD_WINDOWS_WIDTH', cast=int)
word_windows_step = 6  # config(option='WORD_WINDOWS_STEP', cast=int)

# Initialize OpenAI API
openai.api_key = config(option='OPENAI_KEY', cast=str)

# Business's data
# company_name = "SIF"
# google_sheet_id = "1iFEXejmbVuHr3_L2LeEPO52rZ4Frln3CxizhhSWlczs"  # SIF
# row_number = 6   # SIF
company_name = "Pasqualin"
google_sheet_id = "1WOXh9AOHWpZ0rSFgD4F083-pUdsQ9R-vIBUkPYSNIgo"  # Pasqualin
sheet_name = "Chiamate"
row_number = 6   # Pasqualin
# company_name = "IGEA"
# google_sheet_id = "1Ahb7h6WbFyshmD6co5Rjhp8nT70VVaZvm18k9Jk6fIA"  # IGEA
# row_number = 5  # IGEA
# sheet_name = "Gruppo_Farmacie"

embedding_file = company_name + '_embeddings.json'
queries_file = company_name + '_queries.json'
use_cache = False

url = f"https://docs.google.com/spreadsheets/d/{google_sheet_id}/gviz/tq?tqx=out:csv&sheet={sheet_name}"

if not use_cache:  # load sentences
    print(f"Downloading {url}")
    response = requests.get(url)
    assert response.status_code == 200, 'Failed to download data'
    # Parse CSV
    csv_reader = csv.reader(io.StringIO(response.text))
    next(csv_reader)  # skip header
    rows = [row for row in csv_reader]
    print(f"N of rows: {len(rows)}")
    sentences = [row[row_number] for row in rows if row[row_number] != "NA"]
    print(f"N of sentences: {len(sentences)}")
    print(f"First sentence: {sentences[0]}")

    embeddings = []
    queries = []
    i = 0
    for sentence in sentences:
        i += 1
        query_list = produce_windows(q=sentence, width=word_windows_width, step=word_windows_step)
        query_list = [q for q in query_list if len(q.split()) > 6]
        if len(query_list) == 0:
            continue
        try:
            result = openai.Embedding.create(
                model=embedding_model,
                input=query_list
            )
            for e in result["data"]:
                embeddings.append(e["embedding"])
            queries.extend(query_list)
        except Exception as e:
            print(f"Error sending {query_list}\nException: {e}")
            continue
        if i % 10 == 0:
            print(f"Embedded sentence {i}")
    with open(file=embedding_file, mode='w') as f:
        json.dump(embeddings, f)
    with open(file=queries_file, mode='w') as f:
        json.dump(queries, f)
else:
    with open(file=embedding_file, mode='r') as f:
        embeddings = json.load(f)
    with open(file=queries_file, mode='r') as f:
        queries = json.load(f)

assert len(embeddings) == len(queries)

all_n_clusters = [3, 4, 5, 6, 8, 10, 12]
results = {}
for n_clusters in all_n_clusters:
    kmeans = KMeans(n_clusters=n_clusters, init="k-means++",  n_init='auto')
# Cluster embeddings
    kmeans.fit(np.array(embeddings))
    predictions = kmeans.predict(embeddings)
    results[n_clusters] = silhouette_score(embeddings, predictions)

# redo for the best
# NB Adding 1 to best size (test)
best_size = max(results, key=results.get) + 1
print(f"Optimal number of cluster: {best_size}")
kmeans = KMeans(n_clusters=best_size, init="k-means++",  n_init='auto')
# Cluster embeddings
kmeans.fit(np.array(embeddings))

# list same len as query_list, each element is the cluster [0, 2, ....]
cluster_assignments = kmeans.labels_

# Get cluster centers
cluster_centers = kmeans.cluster_centers_

# Create a dictionary to store sentences by cluster
clustered_sentences = {}
for i in range(best_size):
    clustered_sentences[i] = []

# Assign sentences to clusters
for i, label in enumerate(cluster_assignments):
    clustered_sentences[label].append((queries[i], i))

# Function to calculate Euclidean distance
def embedding_distance(a, b):
    # np.linalg.norm(A - B)
    return 1 - (np.dot(a, b) + 1)/2

# Extract 10 sentences closest to each cluster center
closest_to_center = {}
for i, center in enumerate(cluster_centers):
    distances = []
    for sentence, idx in clustered_sentences[i]:
        distance = embedding_distance(center, embeddings[idx])
        distances.append((sentence, distance))

    # Sort sentences by distance to center
    sorted_distances = sorted(distances, key=lambda x: x[1])

    # Extract 10 closest sentences
    closest_to_center[i] = [x[0] for x in sorted_distances[:10]]

# Save closest sentences for each cluster
with open(f"{company_name}", "w") as f:
    json.dump(closest_to_center, f)

# Prepare GPT instruction
for i, sentences in closest_to_center.items():
    print(f"Generating sentences for cluster {i}: {sentences}")
    messages = [{"role": "system",
                 "content": "Ti do una lista di 10 frasi. Queste frasi sono scritte male. Produci 10 frasi diverse, scritte molto bene, in Italiano, con lo stesso significato, separate da ';'. Non devono apparire nomi, cognomi, indirizzi, numeri di telefono."},
                {"role": "user",
                 "content": json.dumps(sentences)}]

    gpt_result = call_gpt_completion(messages=messages, model=completion_model)

    print(f"GPT: {gpt_result}")
    final_text = json.dumps(gpt_result.get("result", {}).get("choices", [{}])[0].get("message", {}).get("content", "NO CONTENT"))
    with open(company_name + "_gpt.txt", "a") as f:
        f.write(final_text)
        f.write("\n\n")

