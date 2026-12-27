from playwright.sync_api import sync_playwright

with sync_playwright() as p:

    browser = p.chromium.launch(headless=False)

    page = browser.new_page()

    page.goto(
        "https://quotes.toscrape.com/js/",
        wait_until="domcontentloaded"
    )

    page.locator(".quote").first.wait_for(
        state="visible",
        timeout=10000
    )

    quotes = page.locator(".quote")

    print("Number of quotes:", quotes.count())

    for quote in quotes.all():
        text = quote.locator(".text").inner_text()
        author = quote.locator(".author").inner_text()

        print(author, text)

    browser.close()
