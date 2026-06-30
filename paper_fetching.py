import requests
import xml.etree.ElementTree as ET
from sentence_transformers import SentenceTransformer
from urllib.parse import quote
import faiss
import numpy as np
import os
from openai import OpenAI
from dotenv import load_dotenv

load_dotenv()


def download_pdf(pdf_url, title):
    filename = "".join(
        c for c in title if c.isalnum() or c in (" ", "_", "-")
    ).rstrip()
    filename += ".pdf"

    try:
        response = requests.get(pdf_url, timeout=20)
        response.raise_for_status()
        return response.content, filename
    except requests.RequestException:
        return None, filename



def search_arxiv(query):
    
    if not query.strip():
        return []

    
    url = f"https://export.arxiv.org/api/query?search_query=all:{quote(query)}&start=0&max_results=50"

    response = requests.get(url)

    root = ET.fromstring(response.text)

    namespace = {'atom': 'http://www.w3.org/2005/Atom'}

    papers = []

    entries = root.findall('atom:entry', namespace)

    
    if not entries:
        return papers

    for entry in entries:

        title = entry.find('atom:title', namespace).text.strip()

        summary = entry.find('atom:summary', namespace).text.strip()

        authors_list = entry.findall('atom:author', namespace)

        paper_url = entry.find('atom:id', namespace).text.strip()

        pdf_url = paper_url.replace("/abs/", "/pdf/") + ".pdf"

        authors = [
            author.find('atom:name', namespace).text
            for author in authors_list
        ]

        papers.append({
            "title": title,
            "summary": summary,
            "authors": authors,
            "paper_url": paper_url,
            "pdf_url": pdf_url
        })

    return papers



def load_model():
  
    return SentenceTransformer('all-MiniLM-L6-v2')


def build_faiss_index(results, model):
    
    documents = [
        (paper["title"] + ". ") * 3 + paper["summary"]
        for paper in results
    ]

    embeddings = model.encode(documents)

    embeddings = np.array(embeddings).astype("float32")

    faiss.normalize_L2(embeddings)

    dimension = embeddings.shape[1]

    index = faiss.IndexFlatIP(dimension)

    index.add(embeddings)

    return index



def retrieve_top_papers(query, results, index, model, num_results):
    query_embedding = model.encode([query])
    query_embedding = np.array(query_embedding).astype("float32")

    faiss.normalize_L2(query_embedding)

 
    if num_results < 1:
        num_results = 1
    elif num_results > len(results):
        num_results = len(results)

    scores, indices = index.search(query_embedding, num_results)

    ranked_papers = []
    for rank, (idx, score) in enumerate(zip(indices[0], scores[0]), 1):
        paper = dict(results[idx])          # copy so we don't mutate the original
        paper["similarity"] = round(score * 100, 2)   # IMPROVEMENT 2: pre-rounded, named clearly
        paper["rank"] = rank
        ranked_papers.append(paper)

    return ranked_papers



_hf_client = OpenAI(
    base_url="https://router.huggingface.co/v1",
    api_key=os.getenv("HF_TOKEN"),
)


def generate_explanation(selected_paper):
    prompt = f"""
You are an expert AI research assistant.

The user has ALREADY read the title, authors, and abstract shown above.

DO NOT repeat or rewrite the abstract.

Instead, explain the paper using the following headings:

1. Problem Statement
2. Methodology
3. Key Contributions
4. Advantages
5. Limitations
6. Future Scope

Explain everything in simple language suitable for a college student.

Paper Title:
{selected_paper['title']}

Abstract:
{selected_paper['summary']}
"""

    completion = _hf_client.chat.completions.create(
        model="Qwen/Qwen2.5-3B-Instruct:featherless-ai",
        messages=[
            {
                "role": "user",
                "content": prompt
            }
        ],
    )

    explanation = completion.choices[0].message.content
    explanation = explanation.replace("\\n", "\n")

    return explanation                      