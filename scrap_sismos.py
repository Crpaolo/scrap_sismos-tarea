import requests
from bs4 import BeautifulSoup
import boto3
import uuid
import os


def lambda_handler(event, context):
    url = "https://ultimosismo.igp.gob.pe/ultimo-sismo/sismos-reportados"

    try:
        response = requests.get(url, timeout=10)
    except Exception as e:
        return {
            "statusCode": 500,
            "body": f"Error al acceder a la página del IGP: {str(e)}"
        }

    if response.status_code != 200:
        return {
            "statusCode": response.status_code,
            "body": f"Error al acceder a la página del IGP. Código HTTP: {response.status_code}"
        }

    soup = BeautifulSoup(response.content, "html.parser")

    table = soup.find("table")
    if not table:
        return {
            "statusCode": 404,
            "body": "No se encontró la tabla de sismos en la página del IGP."
        }

    headers = [th.get_text(strip=True) for th in table.find_all("th")]

    rows_data = []

    tbody = table.find("tbody")
    tr_rows = tbody.find_all("tr") if tbody else table.find_all("tr")[1:]

    for tr in tr_rows:
        cells = tr.find_all("td")
        if not cells:
            continue

        row_dict = {}
        for i in range(min(len(headers), len(cells))):
            header_name = headers[i] if headers[i] else f"col_{i}"
            row_dict[header_name] = cells[i].get_text(strip=True)

        rows_data.append(row_dict)

    rows_data = rows_data[:10]

    if not rows_data:
        return {
            "statusCode": 500,
            "body": "No se pudieron extraer filas de sismos desde la tabla del IGP."
        }

    dynamodb = boto3.resource("dynamodb")
    table_name = os.environ["SISMOS_TABLE_NAME"]
    table = dynamodb.Table(table_name)

    scan = table.scan()
    with table.batch_writer() as batch:
        for item in scan.get("Items", []):
            batch.delete_item(Key={"id": item["id"]})

    items_insertados = []
    for idx, row in enumerate(rows_data, start=1):
        item = row.copy()
        item["id"] = str(uuid.uuid4())
        item["n"] = idx
        table.put_item(Item=item)
        items_insertados.append(item)

    return {
        "statusCode": 200,
        "body": items_insertados
    }
