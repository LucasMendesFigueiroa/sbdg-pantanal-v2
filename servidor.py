"""
Ponto de entrada da aplicacao.

    .venv\\Scripts\\python servidor.py

Depois abra http://localhost:5000 no navegador.
"""

from __future__ import annotations

import os

from dotenv import load_dotenv

from app import cria_app

load_dotenv()
aplicacao = cria_app()

if __name__ == "__main__":
    porta = int(os.getenv("PORT", "5000"))
    # debug=False: o reloader abriria um segundo pool de conexoes.
    aplicacao.run(host="127.0.0.1", port=porta, debug=False)
