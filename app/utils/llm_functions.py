import json
from json import JSONDecodeError

import numpy as np
import openai
import pandas as pd
from typing import Optional, Dict
from logging import Logger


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
