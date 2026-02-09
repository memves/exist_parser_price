#!/usr/bin/env python3
# coding: utf-8

import requests
import re
import time
import random
import pandas as pd
from bs4 import BeautifulSoup
from urllib.parse import urljoin
import os

BASE_URL = "https://www.exist.ru"
ARTICLES_FILE = "article.txt"

HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                  "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
    "Accept-Language": "ru-RU,ru;q=0.9"
}

session = requests.Session()
session.headers.update(HEADERS)

SLEEP_MIN = 0.4
SLEEP_MAX = 0.8

def log(*a):
    print(*a)

def parse_price(text):
    if not text:
        return None
    t = text.replace('\xa0', '').replace('₽', '').lower()
    t = t.replace('от', '').strip()
    m = re.search(r'(\d+)', t)
    return int(m.group(1)) if m else None

def read_articles(path):
    with open(path, "r", encoding="utf-8") as f:
        return [x.strip() for x in f if x.strip()]

# 1. Получаем pid Geely
def get_geely_pid(article):
    url = f"{BASE_URL}/Price/?pcode={article}"
    r = session.get(url, timeout=15)
    soup = BeautifulSoup(r.text, "html.parser")

    for a in soup.select("a[href*='pid=']"):
        txt = a.get_text(" ", strip=True).lower()
        if "geely" in txt:
            return urljoin(BASE_URL, a["href"])

    return None

# 2. Парсим цены на pid-странице
def parse_pid_prices(pid_url):
    r = session.get(pid_url, timeout=15)
    soup = BeautifulSoup(r.text, "html.parser")

    prices = []

    rows = soup.select(".pricerow")
    log(f"    Найдено pricerow: {len(rows)}")

    for row in rows:
        price_el = (
            row.select_one(".price") or
            row.select_one(".price__value") or
            row.select_one(".price-block__price") or
            row.select_one("[data-price]") or
            row.select_one(".price__wrapper")
        )

        if not price_el:
            continue

        raw = price_el.get_text(" ", strip=True)
        price = parse_price(raw)

        if price:
            prices.append(price)

    # fallback: если вдруг верстка другая
    if not prices:
        for el in soup.find_all(text=re.compile(r'₽')):
            p = parse_price(el)
            if p:
                prices.append(p)

    return prices


def main():
    articles = read_articles(ARTICLES_FILE)
    results = []

    log(f"Найдено артикулов: {len(articles)}\n")

    for i, art in enumerate(articles, 1):
        log(f"[{i}/{len(articles)}] {art}")

        try:
            pid_url = get_geely_pid(art)

            if not pid_url:
                log("  ❌ Geely pid не найден")
                results.append({
                    "Артикул": art,
                    "Мин_цена": 0
                })
                continue

            log(f"  PID: {pid_url}")

            prices = parse_pid_prices(pid_url)

            if not prices:
                log("  ❌ Цены не найдены")
                results.append({
                    "Артикул": art,
                    "Мин_цена": 0
                })
            else:
                min_price = min(prices)
                log(f"  ✅ Мин цена: {min_price} ₽")
                results.append({
                    "Артикул": art,
                    "Мин_цена": min_price
                })

        except Exception as e:
            log("  ❌ Ошибка:", e)
            results.append({
                "Артикул": art,
                "Мин_цена": 0
            })

        time.sleep(random.uniform(SLEEP_MIN, SLEEP_MAX))

    df = pd.DataFrame(results)
    df.to_excel("exist_geely_original_min.xlsx", index=False)
    log("\n✅ Готово: exist_geely_original_min.xlsx")

if __name__ == "__main__":
    main()
