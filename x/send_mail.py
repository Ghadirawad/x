@app.get("/admin/get-languages")
def admin_get_languages_from_sheet():
    try:
        # Only allow logged-in admins
        admin = session.get("admin")
        if not admin:
            return redirect(url_for("admin_login"))

        # flaskwebmail
        # Create a google sheet
        # share and make it visible to "anyone with the link"
        # In the link, find the ID of the sheet. Here: ...
        url = f"https://docs.google.com/spreadsheets/d/{x.google_spread_sheet_key}/export?format=csv&id={x.google_spread_sheet_key}"
        res = requests.get(url=url)
        csv_text = res.content.decode('utf-8')
        csv_file = io.StringIO(csv_text)

        data = {}
        reader = csv.DictReader(csv_file)
        ic(reader)

        for row in reader:
            item = {
                'english': row['english'],
                'danish': row['danish'],
                'spanish': row['spanish']
            }
            data[row['key']] = item

        json_data = json.dumps(data, ensure_ascii=False, indent=4)

        with open("dictionary.json", 'w', encoding='utf-8') as f:
            f.write(json_data)

        return "ok"
    except Exception as ex:
        ic("ADMIN GET LANGUAGES ERROR", ex)
        return "error", 500
