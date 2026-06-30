from app.modules.database.service import DatabaseService


def test_parse_halalsignalz_stock_list_extracts_symbol_name_sector() -> None:
    html = """
    <html>
      <body>
        <h2>Technology & Software (2)</h2>
        <ul>
          <li>• Apple Inc (AAPL) – (AAOIFI, MSCI)</li>
          <li>• Microsoft Corp (MSFT) – (AAOIFI, MSCI)</li>
        </ul>
        <h2>Healthcare & Biotech (1)</h2>
        <ul>
          <li>• Novo Nordisk (NVO) – (AAOIFI)</li>
        </ul>
      </body>
    </html>
    """

    rows = DatabaseService._parse_halalsignalz_stock_list(html)
    by_symbol = {row["symbol"]: row for row in rows}

    assert "AAPL" in by_symbol
    assert "MSFT" in by_symbol
    assert "NVO" in by_symbol

    assert by_symbol["AAPL"]["company_name"] == "Apple Inc"
    assert by_symbol["AAPL"]["sector"] == "Technology & Software"
    assert by_symbol["NVO"]["sector"] == "Healthcare & Biotech"
