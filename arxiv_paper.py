import requests
import xml.etree.ElementTree as ET


def search_arxiv(query):

    url = f"http://export.arxiv.org/api/query?search_query=all:{query}&start=0&max_results=5"

    response = requests.get(url)

    root = ET.fromstring(response.text)

    namespace = {'atom': 'http://www.w3.org/2005/Atom'}

    papers = []

    for entry in root.findall('atom:entry', namespace):

        title = entry.find('atom:title', namespace).text.strip()

        summary = entry.find('atom:summary', namespace).text.strip()

        authors_list = entry.findall('atom:author', namespace)

        authors = [
            author.find('atom:name', namespace).text
            for author in authors_list
        ]

        papers.append({
            "title": title,
            "summary": summary,
            "authors": authors
        })

    return papers


query = input("Enter a topic: ")

results = search_arxiv(query)

for i, paper in enumerate(results, 1):

    print(f"\nPaper {i}")

    print("Title:", paper["title"])

    print("Authors:", ", ".join(paper["authors"]))

    print("\nAbstract:")
    print(paper["summary"])

    