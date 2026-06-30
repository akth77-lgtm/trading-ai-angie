"""Seed a manually curated list of halal-compliant stock symbols into sharia_screening_profiles."""
from __future__ import annotations

import sys
import os

# Allow running from repo root: python backend/scripts/seed_halal_symbols.py
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.modules.database.connection import SessionLocal, initialize_database
from app.modules.database.service import DatabaseService
from app.modules.database.schemas import ShariaScreeningProfileUpsert

HALAL_SYMBOLS: list[str] = [
    "TSLA", "AMD", "GOOG", "GOOGL", "MITQ", "AMZN", "MSFT", "JNJ", "CSCO", "PG",
    "INTC", "PYPL", "CAT", "SPOT", "KO", "ABNB", "RIVN", "SOPA", "ISPC", "MRK",
    "SEDG", "FSLR", "XERS", "PAYX", "MSM", "AVO", "GRC", "ADMA", "RIGL", "INGN",
    "CELH", "TAL", "EDU", "JOB", "CTKB", "PHR", "CTSH", "MGNI", "ACN", "SSYS",
    "DLO", "CRCT", "COLM", "CNET", "GRMN", "NVDA", "BLNK", "AGL", "V", "ADSK",
    "CRWD", "OKTA", "DOCU", "PATH", "ESTC", "SONO", "CHWY", "SNOW", "DSP", "PUBM",
    "ERII", "ENPH", "RBLX", "KLIC", "MU", "VXRT", "FTK", "BB", "CRM", "APT",
    "IBM", "BIIB", "RPM", "SMPL", "AVGO", "FC", "KRUS", "FIZZ", "QLYS", "TTD",
    "LQDA", "HD", "PSTV", "CPNG", "ORCL", "WWD", "PAYS", "MKC", "FTV", "SUPN",
    "CHRW", "PCOR", "NTIC", "LNN", "WDFC", "PSMT", "AEHR", "ETN", "SGML", "HNST",
    "CHPT", "VRTX", "JMIA", "FCX", "ADI", "QCOM", "SHOP", "ABT", "ABBV", "GILD",
    "HON", "QS", "BBY", "LUCD", "GE", "NKE", "AYI", "CMC", "INFY", "NEO",
    "SNA", "GLW", "CMI", "PL", "BE", "MA", "PLD", "CRS", "NUE", "ALGN",
    "SSY", "LSCC", "PXLW", "NOK", "PRVA", "CF", "ONON", "ONTF", "LOGI", "ZS",
    "DASH", "NXGL", "XPO", "AQST", "PBYI", "HSY", "AAOI", "LUV", "AMSC", "AVPT",
    "REGN", "SFIX", "KULR", "YSG", "ASML", "FAST", "DUOT", "UNP", "CIEN", "MED",
    "NTAP", "LIN", "BSX", "ECOR", "CXDO", "BGLC", "ITRI", "CRSR", "FTEK", "PSA",
    "GFS", "W", "A", "RHI", "STRR", "BNTX", "AGI", "ALLE", "MMM", "AUPH",
    "BEEM", "WYY", "HIHO", "AOSL", "ACVA", "ALGM", "JNPR", "MXL", "EBAY", "CLX",
    "CR", "CVLT", "LRN", "ELS", "MMYT", "UL", "APH", "ADP", "CALX", "PESI",
    "UDMY", "LMB", "AIT", "TEAM", "CLFD", "FLEX", "EXP", "ALB", "DDS", "SNY",
    "VEEE", "GSK", "GIL", "SNDR", "RGLD", "SVM", "ASAN", "LLY", "SIDU", "DRD",
    "BJ", "S", "MLM", "SHW", "VMC", "ECL", "RS", "OFLX", "WMS", "BKNG",
    "AZO", "CMG", "MELI", "DECK", "RACE", "CSL", "GHC", "EL", "KMB", "BIO",
    "RSKD", "NOW", "WDC", "RMD", "DOV", "DXCM", "AZN", "TME", "MRAM", "ANF",
    "DLB", "RL", "ELA", "COCO", "ATGE", "AZTA", "NRXP", "WDAY", "VTEX", "ACMR",
    "TT", "ZETA", "NDAQ", "CRUS", "SANM", "NXPI", "FN", "ZTS", "EPAM", "IONS",
    "PNR", "ROG", "EW", "CAH", "CRL", "CL", "CPRT", "CTVA", "EMR", "EQIX",
    "EXPE", "GWW", "HAS", "ON", "HWM", "ITW", "IR", "J", "JCI", "K",
    "MAS", "ODFL", "PKG", "PWR", "ROK", "ROST", "FLS", "HCSG", "CLS", "DOX",
    "VMEO", "XPER", "BR", "DT", "ATI", "TASK", "BCC", "SFM", "BAH", "DFIN",
    "ARCB", "CHD", "DUOL", "EVGO", "FIVE", "FSLY", "FTNT", "HUSA", "IPGP", "LSPD",
    "MDT", "MIR", "PEN", "RNG", "TRUE", "WIX", "WM", "AMPG", "MOD", "HAYW",
    "EGAN", "SCCO", "BLD", "MRSN", "ALV", "LRCX", "IMAX", "BL", "SNPS", "TXG",
    "DIBS", "AMWL", "AUDC", "MVST", "AGYS", "VRSN", "AMKR", "WSO", "APPF", "KEYS",
    "TEL", "AEIS", "FOLD", "PLX", "WRBY", "PETV", "PLAB", "MNKD", "OPRX", "TPL",
    "CSGP", "DAIO", "KSCP", "FROG", "TMO", "AG", "UCL", "COE", "CTS", "INCY",
    "CARR", "TDY", "GHM", "HUYA", "TDC", "NWSA", "LYV", "FTCI", "MNDY", "ACLS",
    "VRAR", "CURI", "MDB", "PANW", "GNE", "ESCA", "STE", "OMC", "TR", "MPWR",
    "HUBS", "ALNY", "FNGR", "TRVG", "FEMY", "STM", "MCHP", "CDNS", "ANSS", "TYL",
]


def main() -> None:
    initialize_database()
    service = DatabaseService()
    db = SessionLocal()

    inserted = 0
    updated = 0

    try:
        for symbol in HALAL_SYMBOLS:
            existing = service.get_sharia_profile_by_symbol(db, symbol)
            payload = ShariaScreeningProfileUpsert(
                symbol=symbol,
                compliance_status="compliant",
                source="manual",
                notes="seeded_manually",
            )
            service.upsert_sharia_profile(db, payload)
            if existing is None:
                inserted += 1
            else:
                updated += 1
    finally:
        db.close()

    total = inserted + updated
    print(f"Done. {total} symbols processed ({inserted} new, {updated} updated).")
    print(f"Total halal symbols in seed list: {len(HALAL_SYMBOLS)}")


if __name__ == "__main__":
    main()
