"""
Aplicacao web do Projeto Pratico CSI803 -- SBDG do bioma Pantanal.

A aplicacao e cliente do SGBD por driver (psycopg): nao e a interface do
proprio SGBD, nem uma casca de linha de comando, que e o que o enunciado
proibe. Toda consulta espacial roda no PostGIS.
"""

from __future__ import annotations

import datetime as _dt
import os

from dotenv import load_dotenv
from flask import Flask, jsonify, render_template
from flask.json.provider import DefaultJSONProvider

from . import db


class JSONIso(DefaultJSONProvider):
    """
    Datas em ISO 8601, nao no formato RFC 822 do Flask.

    O padrao do Flask serializa uma data como "Sat, 31 Oct 2026 00:00:00 GMT",
    que nenhum <input type="date"> aceita e que ninguem quer ler numa tabela.
    O ISO ("2026-10-31", "2026-10-31T13:45:00") serve aos dois usos.
    """

    sort_keys = False

    @staticmethod
    def default(objeto):
        if isinstance(objeto, (_dt.date, _dt.datetime)):
            return objeto.isoformat()
        return DefaultJSONProvider.default(objeto)


def cria_app() -> Flask:
    # O .env carrega PGHOST/PGPORT/PGDATABASE/PGUSER/PGPASSWORD no ambiente,
    # de onde a libpq os le. Nenhuma credencial fica no codigo.
    load_dotenv()

    app = Flask(
        __name__,
        static_folder="../static",
        template_folder="../templates",
    )
    app.json = JSONIso(app)

    # Com debug desligado o Jinja guarda o template compilado em cache, e uma
    # edicao no index.html so aparece depois de reiniciar o servidor -- o que
    # confunde na hora de ajustar a tela. O custo de reconferir o arquivo a
    # cada requisicao e irrelevante aqui.
    app.config["TEMPLATES_AUTO_RELOAD"] = True

    # O Flask ordena as chaves do JSON por padrao, o que embaralha as colunas
    # da tabela na tela: o SELECT escolhe a ordem de leitura (nome primeiro,
    # numeros depois) e essa ordem precisa chegar ao cliente.
    app.json.sort_keys = False

    db.init_pool()

    from . import camadas, consultas, edicao, espacial, estatisticas

    app.register_blueprint(camadas.bp)
    app.register_blueprint(consultas.bp)
    app.register_blueprint(espacial.bp)
    app.register_blueprint(edicao.bp)
    app.register_blueprint(edicao.bp_areas)
    app.register_blueprint(estatisticas.bp)

    @app.get("/")
    def inicio():
        return render_template("index.html")

    @app.get("/api/saude")
    def saude():
        """Diagnostico rapido: a aplicacao fala com o banco?"""
        versao = db.valor("SELECT postgis_version()")
        total = db.valor("SELECT count(*) FROM foco_calor")
        return jsonify({
            "ok": True,
            "banco": os.getenv("PGDATABASE", "(padrao)"),
            "postgis": versao,
            "focos": total,
        })

    @app.errorhandler(404)
    def nao_encontrado(_e):
        return jsonify({"erro": "recurso nao encontrado"}), 404

    return app
