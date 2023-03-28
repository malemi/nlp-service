import numpy as np
import openai
import pandas as pd
from typing import Optional
import pickle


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


def answer_question(question: str,
                    questions_embeddings: dict[(str, str), np.array],
                    qa_df: pd.DataFrame,
                    completions_model: str,
                    embedding_model: str) -> Optional[str]:

    docs = order_document_sections_by_query_similarity(query=question, queries_embeddings=questions_embeddings,
                                                       embedding_model=embedding_model
                                                       )

    print([(f"sim {r[0]}", f"question: {qa_df.iloc[r[1]].question}", f"answer: {qa_df.iloc[r[1]].answer}") for r in docs[:5]])

    if float(docs[0][0]) > 0.85:
        print(f"Found first context, sim = {docs[0][0]}")
        context = qa_df.iloc[docs[0][1]].answer
        if float(docs[1][0]) > 0.9:
            print(f"Found second context, sim = {docs[1][0]}")
            context += ". " + qa_df.iloc[docs[1][1]].answer
    else:
        print(f"No context, sim = {docs[0][0]}")
        return None

    response = openai.Completion.create(
        model=completions_model,
        prompt=f"""Answer the question as truthfully as possible using only the information provided in the context below. Answer in the same language of the question. Be helpful and provide as much information as possible. Always show that you are happy to answer the question. The answer must be less than 150 words. If you cannot find the information in the context, or if there is any vulgarity, say "NO ANSWER".

        Context: {context}

        Question: {question}
        Answer:""",
        temperature=0,
        max_tokens=500,
        top_p=0,
        frequency_penalty=0,
        presence_penalty=0.31
    )
    if len(response['choices']) > 0:
        ans = response['choices'][0]['text']
        if "NO ANSWER" in ans:
            return None
        else:
            return response['choices'][0]['text']
    else:
        return None

