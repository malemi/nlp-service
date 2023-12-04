import json
from json import JSONDecodeError

import numpy as np
import openai
import pandas as pd
from typing import Optional, Dict
from logging import Logger
import tiktoken
from typing import List, Dict, Set
from sklearn.metrics.pairwise import cosine_similarity
import requests

def get_openai_embedding(text: str, embedding_model: str) -> list[float]:
    result = openai.Embedding.create(
        model=embedding_model,
        input=text
    )
    return result["data"][0]["embedding"]


def compute_openai_doc_embeddings(df: pd.DataFrame, field: str, embedding_model: str) -> Optional[dict[tuple[str, str], list[float]]]:
    """
    Create an embedding for each row in the dataframe using the OpenAI Embeddings API.

    Return a dictionary that maps between each embedding vector and the index of the row that it corresponds to:
    {index: [vector]}
    """
    if field == 'answer':
        return {
            idx: get_openai_embedding(text=r.answer, embedding_model=embedding_model) for idx, r in df.iterrows()
        }
    elif field == 'question':
        return {
            idx: get_openai_embedding(text=r.question.lower(), embedding_model=embedding_model) for idx, r in df.iterrows()
        }
    else:
        print("Unknown field")
        return None


def vector_similarity(x: list[float], y: list[float]) -> float:
    return float(np.dot(np.array(x), np.array(y)))


def order_document_sections_by_query_similarity(query: str,
                                                queries_embeddings: dict[(str, str), np.array],
                                                embedding_model: str
                                                ) -> list[(float, (str, str))]:
    """
    Find the query embedding for the supplied query, and compare it against pre-calculated document embeddings
    to find the most relevant sections.
    """
    query_embedding = get_openai_embedding(text=query.lower(),
                                           embedding_model=embedding_model)

    document_similarities = sorted([
        (vector_similarity(query_embedding, doc_embedding), doc_index) for doc_index, doc_embedding in queries_embeddings.items()
    ], reverse=True)

    return document_similarities


def produce_completion_context(question: str,
                               questions_embeddings: dict[(str, str), np.array],
                               qa_df: pd.DataFrame,
                               embedding_model: str,
                               embedding_threshold: float,
                               logger: Logger) -> Optional[str]:
    """
    Check similarity with all questions in qa_df through embedding distance with question_embeddings,
    then return the answers

    :param question:
    :param questions_embeddings:
    :param qa_df:
    :param embedding_model:
    :param embedding_threshold:
    :param logger:
    :return:
    """
    docs = order_document_sections_by_query_similarity(query=question,
                                                       queries_embeddings=questions_embeddings,
                                                       embedding_model=embedding_model
                                                       )

    logger.info([(f"sim {r[0]}", f"question: {qa_df.iloc[r[1]].question}", f"answer: {qa_df.iloc[r[1]].answer}") for r in docs[:5]])

    # If two different questions are very similar,
    # we take both of them
    if float(docs[0][0]) > embedding_threshold:
        # print(f"Found first context, sim = {docs[0][0]}")
        context = qa_df.iloc[docs[0][1]].answer
        if float(docs[1][0]) > (embedding_threshold + 1.) / 2:
            # print(f"Found second context, sim = {docs[1][0]}")
            context += ". " + qa_df.iloc[docs[1][1]].answer
    else:
        # print(f"No context, sim = {docs[0][0]}")
        return None

    return context


def oscar_answer_question(prompt: str,
                          completions_model: str,
                          max_tokens: int) -> Dict[str, str]:

    response = openai.Completion.create(
        model=completions_model,
        prompt=prompt,
        temperature=0,
        max_tokens=max_tokens,
        top_p=0,
        frequency_penalty=0,
        presence_penalty=0.31
    )
    if len(response['choices']) > 0:
        ans = response['choices'][0]['text']
        # "\n\nOSCAR_FIRST_NAME: \nOSCAR_SURNAME: \nOSCAR_ANSWER: Mi scusi, non ho capito. Pu\u00f2 ripetere la sua richiesta?\nOSCAR_INTENT: no_answer"
        result = {}
        # Update result
        try:
            result = json.loads(ans)
        except JSONDecodeError:
            print(f"Answer from LLM not parsable: \n{ans}")
            [result.update({v.split(':')[0]:  v.split(':')[1].strip()}) for v in ans.splitlines() if len(v)>0  and len(v.split(':')[1].strip())>0]

        if result.get('OSCAR_INTENT') is None:
            return {"score": "0", "text": f"Intent not produced"}
        elif result['OSCAR_INTENT'].lower() in ('', 'no_answer', 'no answer') or result.get("OSCAR_ANSWER", "") == "":
            return {"score": "0", "text": f"No answer"}
        else:
            mess = {"score": "1", "text": "OscarGPT produced correct variables"}
            mess.update(result)
            return mess


def num_tokens_from_string(string: str, encoding_name: str) -> int:
    """Returns the number of tokens in a text string."""
    encoding = tiktoken.get_encoding(encoding_name)
    num_tokens = len(encoding.encode(string))
    return num_tokens


def produce_windows(q: str, width: int, step: int) -> List:
    q = q.replace("\n", " ")
    q_list = q.split()
    return [' '.join(q_list[i:i + width]) for i in range(0, max(len(q_list), len(q_list) - width), step)]


def get_best_intent_from_embedding(df: pd.DataFrame,
                                   query_embeddings: np.array,
                                   threshold: float,
                                   accepted_types: List[str],
                                   business_id: str,
                                   allowed_intents: Set[str]) -> Optional[List[Dict[str, str]]]:
    """
    Get the intent_name for embeddings which have dot product above a threshold and belong to accepted_ids.

    ==> If an intent has business_id and the other has not, takes the one with business_id and discard the other one

    NB df["embeddings"] contains numpy arrays as values.

    Example of output:

    ```
    [{'sentence': 'confermo il mio arrivo', 'intent_type': '__EMBEDDINGS__', 'intent_id': '900730847256780', 'intent_name': 'appointment_confirmed', 'integration_message': {'first': "Voleva confermare l'appuntamento", 'second': ", inoltre voleva confermare l'appuntamento."}, 'answer': {'first': ', {{NLP_APPOINTMENT_CONFIRMED_MESSAGE=}}, ', 'second': ''}, 'row_hash': 'aea8700f11736dc2836917eb9c235a54', 'dot_product': 0.8672506335462569}]

    :param df: a dataframe with 3 columns: "embedding", "intent_type" and any other. "embeddings" is a numpy array. intent_type is a string
    :param query_embeddings: a list of numpy array
    :param threshold: minimum accepted value of the dot product for the output
    :param accepted_types: list of accepted intent_type
    :param business_id: extract also intents for this b_id
    :returns: a list containing the intent_name of the rows where the dot product between query_embedding and the arrays composing df["embeddings"] is above "threshold" and for which df["intent_type"] is in accepted_types
    """

    # Filter df based on accepted_types and allowed_intents
    #filtered_df = df[(df["intent_type"].isin(accepted_types) &   ]
    filtered_df = df[
        (df["intent_name"].isin(allowed_intents) & df["extraction_type"].isin(accepted_types))
        |
        ((df["business_id"] == business_id) & df["extraction_type"].isin(accepted_types))
        ]

    # Cosine matrix
    embedding_list = np.array(filtered_df['embedding'].to_list())
    similarity_matrix = cosine_similarity(embedding_list, query_embeddings)

    # Find max similarity across all queries for each row in the DataFrame
    dot_product = np.max(similarity_matrix, axis=1)

    # dot_products = np.dot(np.vstack(filtered_df["embedding"].values), query_embedding)
    filtered_df['dot_product'] = dot_product

    # Filter based on threshold
    best_intents_df = filtered_df[filtered_df['dot_product'] > threshold]

    if best_intents_df.empty:
        return []

    idx = best_intents_df.groupby('intent_name')['dot_product'].transform(max) == best_intents_df['dot_product']
    best_intents_df = best_intents_df[idx]
    # it happened we had same distance from the same intent, remove duplcates
    best_intents_df = best_intents_df.drop_duplicates(subset=['intent_name'])

    best_intents_df = best_intents_df.sort_values(by="dot_product", ascending=False)

    # If first a row "business_id" is not empty return just this one
    if len(best_intents_df.iloc[0]["business_id"]) > 0:
        best_intents_df = best_intents_df.iloc[[0]]
    elif best_intents_df.shape[0] >= 2:
        if len(best_intents_df.iloc[1]["business_id"]) > 0 and len(best_intents_df.iloc[0]["business_id"]) == 0:
            best_intents_df = best_intents_df.iloc[[1]]
    else:
        best_intents_df = best_intents_df.iloc[:2]

    result = best_intents_df.drop(columns=['embedding']).sort_values(by='dot_product', ascending=False).to_dict(orient='records')

    return result


def get_best_intent_from_bayes(df: pd.DataFrame,
                               intent_probabilities: Dict,  # {intent_name: prob, ...}
                               threshold: float,
                               accepted_types: List[str],
                               business_id: str,
                               allowed_intents: Set[str]) -> Optional[List[Dict[str, str]]]:
    """
    Get the intent_name for embeddings which have probability above a threshold and belong to accepted_ids.

    Example of output:

    ```
    [{'sentence': 'confermo il mio arrivo', 'extraction_type': '__BAYES__', 'intent_id': '900730847256780', 'intent_name': 'appointment_confirmed', 'integration_message': {'first': "Voleva confermare l'appuntamento", 'second': ", inoltre voleva confermare l'appuntamento."}, 'answer': {'first': ', {{NLP_APPOINTMENT_CONFIRMED_MESSAGE=}}, ', 'second': ''}, 'row_hash': 'aea8700f11736dc2836917eb9c235a54', 'probability': 0.8672506335462569}]

    :param df: a dataframe with columns: "embedding", "extraction_type", "business_id" and any other. "embeddings" is a numpy array. extraction_type is a string
    :param intent_probabilities: a list of numpy array
    :param threshold: minimum accepted value of the dot product for the output
    :param accepted_types: list of accepted extraction_type
    :returns: a list containing the intent_name of the rows
    """

    # Filter df based on accepted_types and allowed_intents
    filtered_df = df[
        (df["intent_name"].isin(allowed_intents) & df["extraction_type"].isin(accepted_types))
        |
        ((df["business_id"] == business_id) & df["extraction_type"].isin(accepted_types))
        ]

    # Filter rows where intent_name is a key in the probabilities dictionary
    filtered_df = filtered_df[filtered_df['intent_name'].isin(intent_probabilities.keys())]

    # Create a new 'probability' column with values from the probabilities dictionary
    filtered_df['probability'] = filtered_df['intent_name'].map(intent_probabilities)

    # Filter based on threshold
    best_intents_df = filtered_df[filtered_df['probability'] > threshold]

    if best_intents_df.empty:
        return []

    # only return one intent per distance
    idx = best_intents_df.groupby('intent_name')['probability'].transform(max) == best_intents_df['probability']
    best_intents_df = best_intents_df[idx]

    best_intents_df = best_intents_df.sort_values(by="probability", ascending=False)

    if best_intents_df.shape[0] > 1:
        if best_intents_df.iloc[0]["extraction_type"] == "__BAYES__":
            # Filter df based on "__BAYES__"
            best_intents_df = best_intents_df[best_intents_df["extraction_type"] == "__BAYES__"]
            # Take two intents only when they are really close to training sentences
            if best_intents_df["probability"].iloc[1] > best_intents_df["probability"].iloc[0]*0.97:
                best_intents_df = best_intents_df.iloc[:2]
            else:
                best_intents_df = best_intents_df.iloc[[0]]
        else:
            # If first row's "business_id" is not "__BAYES__", return only that row
            best_intents_df = best_intents_df.iloc[[0]]

    result = best_intents_df.drop(columns=['embedding']).sort_values(by='probability', ascending=False).to_dict(orient='records')

    return result


def call_gpt_completion(messages, model, functions=None,
                        function_call=None,
                        temperature=0.75,
                        max_token=None
                        ) -> dict:
    """
    example of "result":
    {'id': 'chatcmpl-89wyRJ45bsyptXLodWPo9HiB1IRpi',
     'object': 'chat.completion',
     'created': 1697382339,
     'model': 'gpt-4-0613',
     'choices': [{'index': 0,
       'message': {
            'role': 'assistant',
            'content': 'Sure, the first available day is Monday 16 October 2023. Would that day work for you?'
             },
       'finish_reason': 'stop'}],
     'usage': {'prompt_tokens': 568, 'completion_tokens': 22, 'total_tokens': 590}}

    :return: {"text": "All right", "result": Optional[dict]}
    """
    headers = {
        "Content-Type": "application/json",
        "Authorization": "Bearer " + openai.api_key,
    }

    json_data = {"model": model, "messages": messages,
                 "temperature": temperature}
    if functions is not None:
        json_data.update({"functions": functions})
        if function_call is not None:
            json_data.update({"function_call": function_call})
    if max_token is not None:
        json_data.update({"max_token": max_token})

    try:
        response = requests.post(
            "https://api.openai.com/v1/chat/completions",
            headers=headers,
            json=json_data,
        )
        if response.status_code == 200:
            return {"text": "call_gpt OK", "result": response.json()}
        else:
            return {"text": response.json().get("error", {}).get("message", "GPT did not work."),
                    "result": None}

    except Exception as e:
        return {"text": f"Exception: {e}", "result": None}
