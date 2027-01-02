#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
PAROU.PT - Construtor diario da base de dados de horarios
=========================================================

Descarrega os horarios oficiais (GTFS) dos operadores de Portugal e a rede da
Carris Metropolitana (API v2) e grava tudo em gtfs.db, com o MESMO esquema que
a app usa (src/server/db/gtfsDatabase.ts). No fim comprime para gtfs.db.gz e
escreve manifest.json.

- Corre no GitHub Actions (ver .github/workflows/dados.yml), uma vez por dia.
- So usa a biblioteca padrao do Python.
- Se um operador falhar hoje, reaproveita os dados de ontem desse operador
  (da versao anterior publicada), para a app nunca perder linhas.
"""

import collections
import csv
import datetime
import difflib
import email.utils
import gzip
import io
import itertools
import json
import math
import os
import re
import signal
import shutil
import sqlite3
import ssl
import sys
import time
import unicodedata
import urllib.parse
import urllib.request
import zipfile
from zoneinfo import ZoneInfo

from netex_gtfs import netex_para_gtfs
import barraqueiro_oeste
import azoresbus
import acores_ilhas
import altominho
import unir_nap
import circuitos
import flixbus_pt
import toma_caldas
import meio_tejo
import rodest
import stcp_eletricos
import stepp_horarios
import transdev_pdf
import rodalentejo
import ubirider
import tuba_barcelos
import pdf_vdl
import planos_hub
import pdf_rodonorte
import andante
import atlantic_ferries
import atlanticoline
import porto_santo_line
import festivos
import metro_especiais
import metro_f
import festivos_leitor

OUT_DB = "gtfs.db"
OUT_GZ = "gtfs.db.gz"
OUT_MANIFEST = "manifest.json"
PREV_GZ = "anterior.db.gz"
PREV_DB = "anterior.db"

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/124.0 Safari/537.36 PAROU.PT-dados/1.0")
LISBON = ZoneInfo("Europe/Lisbon")
BATCH = 50000
MAX_ZIP_BYTES = 300 * 1024 * 1024
AVISO_DIAS = 14  # avisa quando a validade de um feed acaba dentro deste numero de dias

MDB_CATALOG = "https://files.mobilitydatabase.org/feeds_v2.csv"
CM_API = "https://api.carrismetropolitana.pt/v2"

csv.field_size_limit(10_000_000)

# ---------------------------------------------------------------------------
# OPERADORES (lista inicial com links confirmados)
#   id        -> igual ao que a app ja usa (cp, stcp, metro_porto, carris, ...)
#   mdb       -> palavras para encontrar o espelho no Mobility Database
#   ckan_apis -> portais de dados do Porto (vai buscar o ficheiro mais recente)
#   calendario_semanal -> o portal tem vários ficheiros de vários anos: descarrega todos,
#                         escolhe o que tem o calendário mais recente e, se as datas já
#                         passaram há no máximo N dias, usa o horário semanal (com nota)
# ---------------------------------------------------------------------------
SEED_FEEDS = [
    {"id": "metro_lisboa", "operator_name": "Metro de Lisboa", "mode": "Metro",
     "url": "https://www.metrolisboa.pt/google_transit/googleTransit.zip",
     "mdb": ["metropolitano de lisboa", "metro de lisboa"]},
    {"id": "carris", "operator_name": "Carris (Lisboa)", "mode": "Autocarro",
     "url": "https://gateway.carris.pt/gateway/gtfs/api/v2.11/GTFS",
     "mdb": ["carris"], "mdb_exclude": ["metropolitana"]},
    {"id": "cp", "operator_name": "CP - Comboios de Portugal", "mode": "Comboio",
     "url": "https://publico.cp.pt/gtfs/gtfs.zip",
     "mdb": ["comboios de portugal"]},
    {"id": "fertagus", "operator_name": "Fertagus", "mode": "Comboio",
     "url": "https://www.fertagus.pt/GTFSTMLzip/Fertagus_GTFS.zip",
     "mdb": ["fertagus"]},
    {"id": "transtejo_soflusa", "operator_name": "Transtejo Soflusa", "mode": "Barco",
     "url": "https://api.ttsl.pt/files/GTFS.ZIP",  # oficial, enviado pela TTSL (28/10/2026)
     "mirror": "https://files.mobilitydatabase.org/mdb-2921/latest.zip",
     "mdb": ["transtejo"]},
    # Atlantic Ferries (Setúbal <-> Tróia): sem GTFS; PDFs por época na página inicial. Ver atlantic_ferries.py.
    {"id": "atlantic_ferries", "operator_name": "Atlantic Ferries (Setúbal – Tróia)", "mode": "Barco",
     "formato": "atlantic_ferries", "url": atlantic_ferries.PAGINA, "mdb": ["atlantic ferries"]},
    # Atlânticoline (barcos entre as ilhas dos Açores): tabela pública do site de reservas, dia a dia. Ver atlanticoline.py.
    {"id": "atlanticoline", "operator_name": "Atlânticoline", "mode": "Barco", "formato": "modulo", "modulo": "atlanticoline",
     "sem_preencher": True, "url": atlanticoline.PAGINA},
    # Porto Santo Line (Funchal <-> Porto Santo): tabela oficial dia a dia, uma página por mês. Ver porto_santo_line.py.
    {"id": "porto_santo_line", "operator_name": "Porto Santo Line", "mode": "Barco",
     # nunca prolongar nem preencher: o navio pára semanas em janeiro e o site publica o ano todo dia a dia
     "sem_preencher": True, "sem_ponte": True,
     "formato": "porto_santo_line", "url": porto_santo_line.INDICE, "mdb": ["porto santo line"]},
    {"id": "mts", "operator_name": "Metro Transportes do Sul", "mode": "Metro",
     "url": "https://mts.pt/imt/MTS-20240129.zip",
     "mdb": ["metro transportes do sul", "mts"]},
    # TCB: o plano de cada época sai primeiro no hub nacional (a 31/12/2026 o ficheiro do site acabava nesse dia); o site é a reserva
    {"id": "tcb_barreiro", "operator_name": "TCB Barreiro", "mode": "Autocarro", "formato": "modulo", "modulo": "planos_hub",
     "rede": "tcb_barreiro", "reserva_gtfs": True,
     "url": "https://backend.tcbarreiro.pt/download-gtfs",
     "mdb": ["barreiro"]},
    {"id": "stcp", "operator_name": "STCP (Porto)", "mode": "Autocarro", "calendario_semanal": 730,
     "ckan_apis": [
         "https://dadosabertos.cm-porto.pt/api/3/action/package_show?id=horarios-paragens-e-rotas-stcp",
         "https://opendata.porto.digital/api/3/action/package_show?id=horarios-paragens-e-rotas-em-formato-gtfs-stcp",
     ],
     "url": "https://dadosabertos.cm-porto.pt/dataset/71490e40-9e19-11f1-84ed-6abdb6d5cf34/resource/51340c18-0ef5-4895-b099-cf7247ea54f4/download/gtfs_feed.zip",
     "mirror": "https://files.mobilitydatabase.org/mdb-2148/latest.zip",
     "mdb": ["transportes colectivos do porto", "stcp"]},
    {"id": "metro_porto", "operator_name": "Metro do Porto", "mode": "Metro", "calendario_semanal": 730,
     "ckan_apis": [
         "https://dadosabertos.cm-porto.pt/api/3/action/package_show?id=horarios-paragens-e-rotas-metro-porto",
         "https://opendata.porto.digital/api/3/action/package_show?id=horarios-paragens-e-rotas-em-formato-gtfs",
     ],
     # O site do Metro tem o GTFS em vigor antes do portal (01/12/2026: inverno até 31/12 no site, abril no portal)
     "pagina_gtfs": "https://www.metrodoporto.pt/pages/337",
     "url": "https://www.metrodoporto.pt/metrodoporto/uploads/document/file/794/google_transit.zip",
     "mirror": "https://dadosabertos.cm-porto.pt/dataset/713a680c-9e19-11f1-84ed-6abdb6d5cf34/resource/28a13723-2af1-4bbb-a2b1-f8b08df8c7e4/download/___",
     "mdb": ["metro do porto"]},
    {"id": "tub_braga", "operator_name": "TUB Braga", "mode": "Autocarro",
     "url": "https://www.tub.pt/developer/gtfs/feed/tub.zip",
     "mdb": ["transportes urbanos de braga", "tub"]},
    {"id": "guimabus", "operator_name": "Guimabus (Guimarães)", "mode": "Autocarro",
     "ckan_apis": ["https://map.mobility.ubiwhere.com/api/3/action/package_show?id=ee6d46e4-9f19-4f4a-ab93-1a3cd69df349"], "ckan_todos": True,
     "url": "https://map.mobility.ubiwhere.com/dataset/ee6d46e4-9f19-4f4a-ab93-1a3cd69df349/resource/08f1ee6c-2d3f-4fb3-a861-5d6fb347a6d4/download/gtfs_gui.zip",
     "mdb": ["guimabus", "guimaraes"]},
    # TUBA: o horário em vigor (desde 14/09/2026) só existe em PDF no site da Câmara; o GTFS aberto (ubiwhere)
    # é de 2025 e serve só de base de paragens e traçados. Ver tuba_barcelos.py.
    # MobiViseuDãoLafões (14 concelhos da CIM Viseu Dão Lafões), Lamego, Mobicab e Vila Real: sem GTFS aberto. Horários e paragens
    # do mapa «Percursos e paragens» que os sites oficiais abrem (ver azoresbus.py); de reserva, os PDFs por linha com as
    # paragens do OpenStreetMap (pdf_vdl.py e pdf_rodonorte.py), que até 30/12/2026 eram a fonte e perdiam paragens e linhas.
    {"id": "mobi_vdl", "operator_name": "MobiViseuDãoLafões", "mode": "Autocarro", "formato": "api_eleven", "rede": "vdl",
     "reserva_formato": "pdf_vdl", "url": pdf_vdl.PAGINA, "mdb": ["viseu dao lafoes", "mobiviseu"]},
    {"id": "lamego", "operator_name": "Transportes de Lamego", "mode": "Autocarro",
     "formato": "api_eleven", "reserva_formato": "pdf_vdl", "rede": "lamego", "url": pdf_vdl.REDES["lamego"]["pagina"], "mdb": ["lamego"]},
    {"id": "mobicab", "operator_name": "Mobicab (Castelo Branco)", "mode": "Autocarro",
     "formato": "api_eleven", "reserva_formato": "pdf_rodonorte", "rede": "mobicab", "url": pdf_rodonorte.REDES["mobicab"]["pagina"], "mdb": ["mobicab"]},
    # Urbanos de Vila Real: os PDFs só têm 15 das 26 linhas (as 11 para as aldeias só estão no mapa). O site dos PDFs recusa os
    # servidores do GitHub (403): na reserva vale a última leitura guardada em copias/vilareal.json.gz (30/12/2026).
    {"id": "urbanos_vila_real", "operator_name": "Urbanos de Vila Real", "mode": "Autocarro",
     "formato": "api_eleven", "reserva_formato": "pdf_rodonorte", "rede": "vilareal", "url": pdf_rodonorte.REDES["vilareal"]["pagina"]},
    {"id": "tuba_barcelos", "operator_name": "TUBA Barcelos", "mode": "Autocarro",
     "formato": "pdf_tuba", "url": tuba_barcelos.PAGINA, "mdb": ["tuba", "barcelos"]},
    # Mobiave: o GTFS aberto (ubiwhere) parou em 31/12/2025. Os horários em vigor vêm da API pública do mapa de percursos
    # do operador (o mesmo sistema da AzoresBus, ver azoresbus.py); se a API falhar, fica o GTFS antigo com o horário
    # semanal (reserva).
    {"id": "mobiave", "operator_name": "Mobiave (Famalicão)", "mode": "Autocarro", "calendario_semanal": 730,
     "formato": "api_eleven", "rede": "mobiave", "reserva_gtfs": True,
     "url": "https://map.mobility.ubiwhere.com/dataset/fe6015e4-86c7-437a-8d31-10759fe21a1d/resource/7ac67ef8-015c-42e8-9546-f6f0be956270/download/gtfs_vnf.zip",
     "mdb": ["mobiave", "famalicao"]},
    {"id": "smtuc", "operator_name": "SMTUC (Coimbra)", "mode": "Autocarro",
     "url": "https://gtfs-api.smtuc.pt/api/static/",  # oficial, indicado pelos SMTUC (23/10/2026)
     "mirror": "https://files.mobilitydatabase.org/mdb-2992/latest.zip",
     "mdb": ["smtuc", "transportes urbanos de coimbra"]},
    # Metro Mondego (metrobus de Coimbra, Miranda do Corvo e Lousã): a AGIT (agência de transportes da região de
    # Coimbra) só publica os horários em NeTEx; o construtor converte-os para GTFS (netex_gtfs.py). Os desenhos das
    # linhas seguem os eixos da rede publicados pela AGIT em dados.gov.pt (CC BY 4.0).
    {"id": "metro_mondego", "operator_name": "Metro Mondego (Coimbra)", "mode": "Autocarro", "formato": "netex",
     # O servidor da AGIT ficou sem responder a ninguém a partir de 23/12/2026: a AGIT publica o mesmo ficheiro no dados.gov.pt
     # (igual hora a hora em 6 dias comparados) e fica aqui uma cópia dele (CC BY 4.0, AGIT) para o último caso
     "dados_gov": "metro-mondego-netex", "copia_repo": ("redes/metro-mondego-netex.zip", "2026-10-24"),
     "url": "https://api.planner.agit.pt/v1/datasets/metro-mondego/distributions/netex/download",
     "desenhos_kml": "https://dados.gov.pt/s/resources/metro-mondego/20260817-153951-91f456a7/rede-metrobus.kmz",
     "mdb": ["metro mondego"]},
    {"id": "vamus", "operator_name": "Vamus Algarve", "mode": "Autocarro",
     "url": "https://drive.google.com/uc?export=download&id=1CM8O4ndsfSJhka42SxFUZ9eB-wE10NqX",
     "mdb": ["vamus"]},
    {"id": "proximo_faro", "operator_name": "Próximo (Faro)", "mode": "Autocarro",
     "url": "https://drive.google.com/uc?export=download&id=1xNHjM7yl-SS1jCkGrvIBBlOhUkFfNBjY",
     "mdb": ["proximo"]},
    {"id": "giro", "operator_name": "GIRO", "mode": "Autocarro",
     "url": "https://drive.google.com/uc?export=download&id=1tkKV40lQlFcLiJhq8SwZQdxNVjFclRCA",
     "mdb": ["giro"]},
    {"id": "sobe_desce_tavira", "operator_name": "Sobe e Desce (Tavira)", "mode": "Autocarro",
     "url": "https://drive.google.com/uc?export=download&id=1C2KBOVsbm__ymWDgU1bXGbP0Gv3D2yo5",
     "mdb": ["sobe e desce", "tavira"]},
    {"id": "horarios_funchal", "operator_name": "Horários do Funchal", "mode": "Autocarro",
     # O ficheiro do site é de 26/10/2026: a 30/12 faltavam-lhe as linhas 198 e 199, que já andavam na rua, e as horas novas da 003, 008,
     # 070, 105 e 181. O da Rede SIGA (o mesmo operador, atualizado em dezembro) traz tudo com os mesmos códigos, só com «op1_» à frente.
     "url": "https://gtfs.tiim.pt/rede-siga/rede-siga-gtfs.zip", "mirror": "https://www.horariosdofunchal.pt/googletransit.zip",
     "agencias": ["1"], "tirar_prefixo": "op1_",
     "mdb": ["horarios do funchal"]},
    # Rede SIGA (Madeira): o IMT Madeira publica num só ficheiro os autocarros dos Horários do Funchal, da SIGA Rodoeste e da
    # CAM (indicado à PAROU pelo IMT em 18/11/2026). O Funchal está acima: aqui entram só a Rodoeste
    # (agência 2) e a CAM (agência 3), cada uma como operador, com as variantes de cada linha juntas pelo número.
    {"id": "siga_rodoeste", "operator_name": "SIGA Rodoeste", "mode": "Autocarro",
     "url": "https://gtfs.tiim.pt/rede-siga/rede-siga-gtfs.zip",
     "agencias": ["2"], "juntar_variantes": True},
    {"id": "cam_madeira", "operator_name": "CAM – Companhia de Autocarros da Madeira", "mode": "Autocarro",
     "url": "https://gtfs.tiim.pt/rede-siga/rede-siga-gtfs.zip",
     "agencias": ["3"], "juntar_variantes": True, "sufixo_variante": True},
    # Barraqueiro Oeste (TUT, Torres Vedras): o operador só publica horários em PDF. O construtor lê os PDFs
    # (pdftotext) e junta-lhes a ordem e as coordenadas das paragens do OpenStreetMap (barraqueiro_oeste.py).
    # Pedido de GTFS feito ao operador a 24/11/2026; quando houver ficheiro oficial, passa a ser esse.
    {"id": "barraqueiro_oeste", "operator_name": "Barraqueiro Oeste (TUT Torres Vedras)", "mode": "Autocarro",
     "formato": "pdf_barraqueiro", "url": barraqueiro_oeste.PAGINA},
    # TOMA (Caldas da Rainha): PDFs da Câmara com a hora em cada paragem; coordenadas do mapa oficial. Ver toma_caldas.py.
    {"id": "toma_caldas", "operator_name": "TOMA (Caldas da Rainha)", "mode": "Autocarro",
     "formato": "pdf_toma", "url": toma_caldas.PAGINA, "sem_preencher": True},
    # Évora e Beja (Rodoviária do Alentejo): horários e paragens do site do próprio operador (ubirider.py)
    {"id": "trevo_evora", "operator_name": "TREVO (Évora)", "mode": "Autocarro",
     "formato": "site_ubirider", "url": ubirider.REDES["trevo_evora"]["pagina"], "sem_preencher": True},
    {"id": "urbanas_beja", "operator_name": "Urbanas de Beja", "mode": "Autocarro",
     "formato": "site_ubirider", "url": ubirider.REDES["urbanas_beja"]["pagina"], "sem_preencher": True},
    # Terceira (MobiAzores/EVT): 21 linhas e 851 paragens do site do operador, no mesmo sistema de Évora e Beja
    {"id": "mobiazores", "operator_name": "MobiAzores (Terceira)", "mode": "Autocarro",
     "formato": "site_ubirider", "url": ubirider.REDES["mobiazores"]["pagina"], "sem_preencher": True},
    # Redes que só existem em folheto, copiadas para circuitos.json
    {"id": "sao_jorge", "operator_name": "Rumo à Natureza (São Jorge)", "mode": "Autocarro", "formato": "circuitos", "rede": "sao_jorge",
     "url": circuitos.REDES["sao_jorge"]["pagina"], "sem_preencher": True},
    {"id": "flores_utc", "operator_name": "UTC (Ilha das Flores)", "mode": "Autocarro", "formato": "circuitos", "rede": "flores_utc",
     "url": circuitos.REDES["flores_utc"]["pagina"], "sem_preencher": True},
    {"id": "gouveia_estrelinha", "operator_name": "Estrelinha (Gouveia)", "mode": "Autocarro", "formato": "circuitos", "rede": "gouveia_estrelinha",
     "url": circuitos.REDES["gouveia_estrelinha"]["pagina"], "sem_preencher": True},
    {"id": "stub_braganca", "operator_name": "STUB (Bragança)", "mode": "Autocarro", "formato": "circuitos", "rede": "stub_braganca",
     "url": circuitos.REDES["stub_braganca"]["pagina"], "sem_preencher": True},
    {"id": "smat_portalegre", "operator_name": "SMAT (Portalegre)", "mode": "Autocarro", "formato": "circuitos", "rede": "smat_portalegre",
     # Só há o horário de Natal (acaba a 3/1/2027): depois disso não se inventa, espera-se pelo normal
     "url": circuitos.REDES["smat_portalegre"]["pagina"], "sem_preencher": True, "sem_ponte": True, "sem_prolongar": True},
    {"id": "aveirobus", "operator_name": "AveiroBus", "mode": "Autocarro", "formato": "circuitos", "rede": "aveirobus",
     "url": circuitos.REDES["aveirobus"]["pagina"], "sem_preencher": True},
    {"id": "muv_viseu", "operator_name": "MUV (Viseu)", "mode": "Autocarro", "formato": "circuitos", "rede": "muv_viseu",
     "url": circuitos.REDES["muv_viseu"]["pagina"], "sem_preencher": True},
    {"id": "tumg", "operator_name": "TUMG (Marinha Grande)", "mode": "Autocarro", "formato": "circuitos", "rede": "tumg",
     "url": circuitos.REDES["tumg"]["pagina"], "sem_preencher": True},
    {"id": "tus_sjm", "operator_name": "TUS (São João da Madeira)", "mode": "Autocarro", "formato": "circuitos", "rede": "tus_sjm",
     "url": circuitos.REDES["tus_sjm"]["pagina"], "sem_preencher": True},
    {"id": "tupr_regua", "operator_name": "TUPR (Peso da Régua)", "mode": "Autocarro", "formato": "circuitos", "rede": "tupr_regua",
     "url": circuitos.REDES["tupr_regua"]["pagina"], "sem_preencher": True},
    {"id": "vaievem_seia", "operator_name": "VaieVem (Seia)", "mode": "Autocarro", "formato": "circuitos", "rede": "vaievem_seia",
     "url": circuitos.REDES["vaievem_seia"]["pagina"], "sem_preencher": True},
    {"id": "anadiasim", "operator_name": "AnadiaSIM (Anadia)", "mode": "Autocarro", "formato": "circuitos", "rede": "anadiasim",
     "url": circuitos.REDES["anadiasim"]["pagina"], "sem_preencher": True},
    {"id": "vieiramob", "operator_name": "VieiraMOB (Vieira do Minho)", "mode": "Autocarro", "formato": "circuitos", "rede": "vieiramob",
     "url": circuitos.REDES["vieiramob"]["pagina"], "sem_preencher": True},
    {"id": "nonio_alcacer", "operator_name": "Nónio (Alcácer do Sal)", "mode": "Autocarro", "formato": "circuitos", "rede": "nonio_alcacer",
     "url": circuitos.REDES["nonio_alcacer"]["pagina"], "sem_preencher": True},
    {"id": "trancoso_sim", "operator_name": "Trancoso SIM", "mode": "Autocarro", "formato": "circuitos", "rede": "trancoso_sim",
     "url": circuitos.REDES["trancoso_sim"]["pagina"], "sem_preencher": True},
    {"id": "barcos_algarve", "operator_name": "Barcos do Algarve", "mode": "Barco", "formato": "circuitos", "rede": "barcos_algarve",
     "url": circuitos.REDES["barcos_algarve"]["pagina"], "sem_preencher": True},
    {"id": "barco_figueira", "operator_name": "Barco da Figueira da Foz", "mode": "Barco", "formato": "circuitos", "rede": "barco_figueira",
     "url": circuitos.REDES["barco_figueira"]["pagina"], "sem_preencher": True},
    {"id": "tua_casa_arruda", "operator_name": "TUA-C.A.S.A. (Arruda dos Vinhos)", "mode": "Autocarro", "formato": "circuitos", "rede": "tua_casa_arruda",
     "url": circuitos.REDES["tua_casa_arruda"]["pagina"], "sem_preencher": True},
    {"id": "moimenta_sim", "operator_name": "Moimenta SIM", "mode": "Autocarro", "formato": "circuitos", "rede": "moimenta_sim",
     "url": circuitos.REDES["moimenta_sim"]["pagina"], "sem_preencher": True},
    {"id": "armamar_sim", "operator_name": "ArmamarSIM", "mode": "Autocarro", "formato": "circuitos", "rede": "armamar_sim",
     "url": circuitos.REDES["armamar_sim"]["pagina"], "sem_preencher": True},
    {"id": "tarouca_municipal", "operator_name": "Transportes de Tarouca", "mode": "Autocarro", "formato": "circuitos", "rede": "tarouca_municipal",
     "url": circuitos.REDES["tarouca_municipal"]["pagina"], "sem_preencher": True},
    {"id": "melgaco_municipal", "operator_name": "Carreiras de Melgaço", "mode": "Autocarro", "formato": "circuitos", "rede": "melgaco_municipal",
     "url": circuitos.REDES["melgaco_municipal"]["pagina"], "sem_preencher": True},
    {"id": "atf_fundao", "operator_name": "Auto Transportes do Fundão", "mode": "Autocarro", "formato": "circuitos", "rede": "atf_fundao",
     "url": circuitos.REDES["atf_fundao"]["pagina"], "sem_preencher": True},
    {"id": "sintra_434", "operator_name": "Sintra 434 e 435 (Scotturb)", "mode": "Autocarro", "formato": "circuitos", "rede": "sintra_434",
     "url": circuitos.REDES["sintra_434"]["pagina"], "sem_preencher": True},
    {"id": "flexibus_almada", "operator_name": "Flexibus (Almada)", "mode": "Autocarro", "formato": "circuitos", "rede": "flexibus_almada",
     "url": circuitos.REDES["flexibus_almada"]["pagina"], "sem_preencher": True},
    {"id": "nisa_social", "operator_name": "Nisa Transporte Social (Câmara de Nisa)", "mode": "Autocarro", "formato": "circuitos", "rede": "nisa_social",
     "url": circuitos.REDES["nisa_social"]["pagina"], "sem_preencher": True},
    {"id": "moura_urbano", "operator_name": "Transporte Urbano de Moura", "mode": "Autocarro", "formato": "circuitos", "rede": "moura_urbano",
     "url": circuitos.REDES["moura_urbano"]["pagina"], "sem_preencher": True},
    {"id": "transfer_golega", "operator_name": "Transfer da Golegã", "mode": "Autocarro", "formato": "circuitos", "rede": "transfer_golega",
     "url": circuitos.REDES["transfer_golega"]["pagina"], "sem_preencher": True},
    {"id": "sines_urbano", "operator_name": "Transporte urbano de Sines", "mode": "Autocarro", "formato": "circuitos", "rede": "sines_urbano",
     "url": circuitos.REDES["sines_urbano"]["pagina"], "sem_preencher": True},
    {"id": "elvas_urbano", "operator_name": "Autocarro urbano de Elvas", "mode": "Autocarro", "formato": "circuitos", "rede": "elvas_urbano",
     "url": circuitos.REDES["elvas_urbano"]["pagina"], "sem_preencher": True},
    # Lezíria: Scalabus (Santarém), TUA (Almeirim), TUC (Cartaxo), rápidas Laranja e Vermelha e Azambuja – Rio Maior
    {"id": "leziria", "operator_name": "RodoLezíria", "mode": "Autocarro", "formato": "stepp", "rede": "leziria",
     "url": "https://www.rodoleziria.pt/", "sem_preencher": True},
    # Alto Minho: um PDF por linha no site da autoridade de transportes (altominho.py)
    {"id": "alto_minho", "operator_name": "Alto Minho (CIM Alto Minho)", "mode": "Autocarro", "formato": "pdf_altominho",
     "url": altominho.SITE + altominho.RAIZ, "sem_preencher": True},
    # Guarda e Covilhã: o mesmo sistema da AzoresBus (mapa público de percursos). O calendário da Guarda acaba a 31/12/2026.
    {"id": "guarda", "operator_name": "Transportes Urbanos da Guarda", "mode": "Autocarro", "formato": "api_eleven",
     "rede": "guarda", "url": azoresbus.REDES["guarda"]["pagina"]},
    {"id": "covilha", "operator_name": "Covilhã Mobilidade", "mode": "Autocarro", "formato": "api_eleven",
     "rede": "covilha", "url": azoresbus.REDES["covilha"]["pagina"]},
    {"id": "pdl_minibus", "operator_name": "MiniBus de Ponta Delgada", "mode": "Autocarro", "formato": "api_eleven",
     "rede": "pdl_minibus", "url": azoresbus.REDES["pdl_minibus"]["pagina"]},
    {"id": "sabugal", "operator_name": "Carreira do Sabugal", "mode": "Autocarro", "formato": "api_eleven",
     "rede": "sabugal", "url": azoresbus.REDES["sabugal"]["pagina"]},
    # Rodoviária do Alentejo (distritos de Évora, Beja e Portalegre e litoral): um PDF por carreira; paragens do STePP (IMT)
    {"id": "rodalentejo", "operator_name": "Rodoviária do Alentejo", "mode": "Autocarro",
     "formato": "pdf_rodalentejo", "url": rodalentejo.PAGINA, "sem_preencher": True},
    # MEIO (Médio Tejo, 13 concelhos): GTFS oficial da RMTejo II no hub nacional (planos_hub.py: 162 linhas, 4966 paragens). De
    # reserva, o livro de horários em PDF, que até 31/12/2026 era a fonte e só tinha 119 linhas e 1241 paragens.
    {"id": "meio_tejo", "operator_name": "MEIO (Médio Tejo)", "mode": "Autocarro", "formato": "modulo", "modulo": "planos_hub",
     "rede": "meio_tejo", "reserva_formato": "pdf_meio", "url": meio_tejo.PAGINA, "sem_preencher": True},
    # Barraqueiro Oeste, Boa Viagem e Ribatejana (Oeste e Lezíria): um PDF por carreira nos sites de cada uma; paragens do STePP
    {"id": "barraqueiro_oeste_linhas", "operator_name": "Barraqueiro Oeste", "mode": "Autocarro", "formato": "pdf_rodest", "rede": "bo", "copia_repo": ("redes/rodest_bo.zip", "2026-12-31"),
     "url": "https://barraqueiro-oeste.pt/horarios-em-pdf/", "sem_preencher": True},
    {"id": "boa_viagem", "operator_name": "Boa Viagem", "mode": "Autocarro", "formato": "pdf_rodest", "rede": "bv", "copia_repo": ("redes/rodest_bv.zip", "2026-12-31"),
     "url": "https://boa-viagem.pt/horarios-em-pdf/", "sem_preencher": True},
    {"id": "ribatejana", "operator_name": "Ribatejana", "mode": "Autocarro", "formato": "pdf_rodest", "rede": "rb", "copia_repo": ("redes/rodest_rb.zip", "2026-12-31"),
     "url": "https://ribatejana.pt/horarios-em-pdf/", "sem_preencher": True},
    # Redes com os horários todos no registo do Estado (STePP, IMT): stepp_horarios.py
    {"id": "tuviana", "operator_name": "TUViana (Viana do Castelo)", "mode": "Autocarro", "formato": "stepp", "rede": "tuviana",
     "url": "https://www.stepp.pt/sigweb/", "sem_preencher": True},
    {"id": "tac", "operator_name": "Rodoviária do Alentejo (TAC)", "mode": "Autocarro", "formato": "stepp", "rede": "tac",
     "url": "https://www.rodalentejo.pt/", "sem_preencher": True},
    # Transdev: um PDF por carreira em transdev.pt/horarios/<região>, com a hora em cada paragem (transdev_pdf.py)
    *[{"id": f"transdev_{k}", "operator_name": v["nome"], "mode": "Autocarro", "formato": "pdf_transdev", "rede": k,
       "url": f"{transdev_pdf.SITE}/horarios/{v['pagina']}", "sem_preencher": True} for k, v in transdev_pdf.REDES.items()],
    {"id": "montemor_urbano", "operator_name": "Transporte Urbano de Montemor-o-Novo", "mode": "Autocarro", "formato": "stepp", "rede": "montemor_urbano",
     "url": stepp_horarios.REDES["montemor_urbano"]["pagina"], "sem_preencher": True},
    # Rodoviária do Oeste: interurbanas pelo registo do Estado, rápidas e urbanas pelos folhetos da empresa
    {"id": "rodoviaria_oeste", "operator_name": "Rodoviária do Oeste", "mode": "Autocarro", "formato": "stepp", "rede": "rodoviaria_oeste",
     "url": "https://rodoviariadooeste.pt/", "sem_preencher": True},
    # AzoresBus (Vale do Ave Açores): todas as carreiras de São Miguel desde 1/9/2026. Sem GTFS publicado; o construtor
    # lê a API pública do mapa do operador (paragens com coordenadas, viagens de cada dia e horas em cada paragem) e
    # monta o GTFS dos próximos dias (azoresbus.py). O Cloudflare do operador bloqueia o servidor, não o construtor.
    {"id": "azoresbus", "operator_name": "AzoresBus (São Miguel)", "mode": "Autocarro",
     "formato": "api_azoresbus", "url": azoresbus.PAGINA},
    # Faial (Farias) e Pico (UTC Pico): só há horários em PDF (os do Pico só em imagem). As tabelas estão transcritas em
    # acores_ilhas.py com o SHA-256 de cada PDF, e as paragens vêm do OpenStreetMap (acores_ilhas_osm.json). A vigia das
    # ilhas falha quando um PDF muda. Pedido de dados à Farias feito a 30/11/2026.
    {"id": "farias_faial", "operator_name": "Farias (Faial)", "mode": "Autocarro",
     "formato": "pdf_acores", "url": acores_ilhas.PAGINA, "sem_preencher": True},
    # Pico: a UTC tem o mapa público de percursos (o mesmo sistema da AzoresBus), com os horários todos, incluindo os de
    # verão; se falhar, ficam as tabelas dos PDFs (acores_ilhas.py)
    # Santa Maria: os horários da TSM vêm do mapa público de percursos (o mesmo sistema da AzoresBus)
    {"id": "tsm_santa_maria", "operator_name": "TSM (Santa Maria)", "mode": "Autocarro", "formato": "api_eleven",
     "rede": "tsm", "url": "https://transportesdesantamaria.com/Schedule", "sem_preencher": True},
    {"id": "utc_pico", "operator_name": "UTC Pico", "mode": "Autocarro", "formato": "api_eleven", "rede": "utc_pico",
     "reserva_formato": "pdf_acores", "url": "https://www.utcpico.pt/Schedule", "sem_preencher": True},
    # FlixBus: o GTFS europeu oficial (semanal, horas em UTC). O construtor fica com as paragens portuguesas e as viagens
    # que param em pelo menos duas, já na hora de Portugal (flixbus_pt.py).
    {"id": "flixbus_pt", "operator_name": "FlixBus", "mode": "Autocarro", "formato": "flixbus_pt", "url": flixbus_pt.URL},
    # Redes intermunicipais publicadas no Ponto de Acesso Nacional (NAP Portugal, nap-portugal.imt-ip.pt), verificadas a
    # 27/11/2026. Em ficheiros com a rede de paragens da região inteira, «agencias» deixa só as paragens que as linhas usam.
    {"id": "sit_coimbra", "operator_name": "SIT Metropolitano (Região de Coimbra)", "mode": "Autocarro",
     "url": "https://gtfs.itbusway.eu/GTFS_SIT_Metropolitano.zip",
     "mirror": "https://busway-cira.pt/it-stock-manager/GTFS/GTFS_SIT_Metropolitano.zip"},
    {"id": "busway_aveiro", "operator_name": "Busway (Região de Aveiro)", "mode": "Autocarro",
     "url": "https://gtfs.itbusway.eu/GTFS_CIRA.zip",
     "mirror": "https://busway-cira.pt/it-stock-manager/GTFS/GTFS_CIRA.zip"},
    {"id": "ave_mobilidade", "operator_name": "Ave Mobilidade (CIM do Ave)", "mode": "Autocarro", "agencias": ["43"],
     # O endereço traz a versão no nome: sem procurar no portal, um horário novo (2027…) nunca entrava
     "ckan_apis": ["https://minhoaccesspoint.eu/api/3/action/package_show?id=d4d6e951-1fb5-45f7-a36f-5484cc79a95d",
                   "https://map.mobility.ubiwhere.com/api/3/action/package_show?id=transporte-publico-cim-ave"], "ckan_todos": True,
     "url": "https://minhoaccesspoint.eu/dataset/d4d6e951-1fb5-45f7-a36f-5484cc79a95d/resource/6c0214b5-cd48-40dd-b62e-47fcacce2af9/download/gtfs_ave_v9.13_20261103-2.zip"},
    {"id": "mov_cavado", "operator_name": "Mov Cávado (CIM do Cávado)", "mode": "Autocarro", "agencias": ["79"],
     "ckan_apis": ["https://minhoaccesspoint.eu/api/3/action/package_show?id=332cc43a-5567-4521-88aa-6a0fc8d11eaa"], "ckan_filtro": r"\bl1\b|_l1\b", "ckan_todos": True,
     "url": "https://minhoaccesspoint.eu/dataset/332cc43a-5567-4521-88aa-6a0fc8d11eaa/resource/b42515d8-f6c6-44dd-bba4-1756d675340a/download/gtfs_cav_9.4.2_20251120_l1.zip"},
    {"id": "transdev_cavado", "operator_name": "Transdev & Avic Cávado (CIM do Cávado)", "mode": "Autocarro", "agencias": ["80"],
     "ckan_apis": ["https://minhoaccesspoint.eu/api/3/action/package_show?id=332cc43a-5567-4521-88aa-6a0fc8d11eaa"], "ckan_filtro": r"\bl2\b|_l2\b", "ckan_todos": True,
     "url": "https://minhoaccesspoint.eu/dataset/332cc43a-5567-4521-88aa-6a0fc8d11eaa/resource/655b4bec-3a0b-45ee-9805-89c0d9cacaab/download/gtfs_cav_v9.4.1_20251120_l2.zip"},
    {"id": "flaviamobil", "operator_name": "Flaviamobil (Alto Tâmega e Barroso)", "mode": "Autocarro",
     "url": "https://go.tmlmobilidade.pt/hub/api/v1/QCY2N/plans/gtfs"},
    {"id": "cim_ttm", "operator_name": "Terras de Trás-os-Montes (rede regular)", "mode": "Autocarro",
     "url": "https://transporte-regular.cim-ttm.pt/MobilityHub.Api/api/Gtfs"},
    # Tâmega e Sousa: o ficheiro traz também os comboios da CP (agência 1094_CP), que já vêm da CP: ficam só os autocarros
    # Região de Leiria (CIMRL): pasta partilhada com um ficheiro por rede (indicada no NAP). TUMG (Marinha Grande) fica de fora
    # enquanto o ficheiro só tiver o horário de verão (acabou a 15/09/2026).
    {"id": "rodoviaria_lis", "operator_name": "Rodoviária do Lis (Região de Leiria)", "mode": "Autocarro",
     "drive_pasta": "1QH90GAg1X49uo4x3PLuG1_Bkd6xKHyjP", "ficheiro": "cimrl.zip",
     "url": "https://drive.google.com/uc?export=download&id=1B0i33HpoO_FjkdkguRQYZ9Rm14NNkn38"},
    {"id": "mobilis_leiria", "operator_name": "Mobilis (Leiria)", "mode": "Autocarro",
     "drive_pasta": "1QH90GAg1X49uo4x3PLuG1_Bkd6xKHyjP", "ficheiro": "mobilis.zip",
     "url": "https://drive.google.com/uc?export=download&id=1B2HDu9DQZPvmySjcM4W3lVAn-d9FBAKe"},
    {"id": "pombus", "operator_name": "Pombus (Pombal)", "mode": "Autocarro",
     "drive_pasta": "1QH90GAg1X49uo4x3PLuG1_Bkd6xKHyjP", "ficheiro": "pombus.zip",
     "url": "https://drive.google.com/uc?export=download&id=1PRYohuED6BUGrvIZN6kSV7b0XmP50gg4"},
    {"id": "tamega_sousa", "operator_name": "Tâmega e Sousa (Transdev e outros)", "mode": "Autocarro", "agencias": ["1", "2", "3", "4"],
     "url": "https://transportes.cimtamegaesousa.pt/Servico/services/consultas.svc/Feed/OpenGTFS"},
]

# Feeds do catalogo que NAO se carregam automaticamente (ja estao acima,
# vem pela API, ou sao demasiado grandes para a app).
DISCOVERY_SKIP = [
    "carris", "metropolitano de lisboa", "metro de lisboa", "comboios de portugal",
    "fertagus", "transtejo", "soflusa", "metro transportes do sul", "barreiro",
    "transportes colectivos do porto", "stcp", "metro do porto", "transportes urbanos de braga",
    "guimabus", "tuba", "mobiave", "smtuc", "transportes urbanos de coimbra", "vamus",
    "proximo", "giro", "sobe e desce", "horarios do funchal", "flixbus",
    "metropolitanos de lisboa", "metro mondego", "rodoeste", "rede siga", "companhia de autocarros da madeira",
    "barraqueiro", "busway", "sit metropolitano", "ave mobilidade", "cavado", "flaviamobil", "tras-os-montes", "tamega", "rodoviaria do lis", "mobilis", "pombus", "azoresbus", "vale do ave acores", "farias", "uniao de transportes dos carvalhos", "viseu dao lafoes", "mobiviseu", "lamego", "mobicab", "urbanos de vila real", "tuvr", "trevo", "urbanas de beja", "rodoviaria do alentejo", "transdev beira", "transdev douro", "transdev alto minho", "cim alto minho", "mobiazores", "mobi azores", "viacao terceirense", "rumo a natureza", "aveirobus", "muv viseu", "mobilidade urbana de viseu", "berrelhas", "tumg", "transportes urbanos da marinha grande", "transportes urbanos de sao joao da madeira", "tupr", "vaievem", "anadiasim", "vieiramob", "nonio", "trancoso sim", "trancososim", "transfer da golega", "stub", "smat", "transporte urbano de sines", "autocarro urbano de elvas", "estrelinha", "rodoleziria", "scalabus", "rodoviaria do oeste", "sabugal", "barraqueiro oeste", "boa viagem", "ribatejana", "tuviana", "meio medio tejo", "rmtejo", "covilha", "transportes urbanos da guarda", "utc pico", "minibus de ponta delgada", "transportes de santa maria",
]

# Só se guardam viagens que funcionam entre ontem e daqui a WINDOW_DAYS dias
# (a base é refeita todos os dias). Isto mantém o ficheiro pequeno.
WINDOW_DAYS = 14
# Dias a prolongar o horário semanal quando o operador não atualiza as datas.
EXTEND_DAYS = 60
# Operadores que publicam só as próximas semanas (SMTUC): continua-se o horário semanal até este número de dias depois
# do fim das datas, se havia serviço na última semana (o ficheiro novo costuma chegar entretanto).
PONTE_DIAS = 21
# Redes que andam o ano todo (as da lista SEED_FEEDS, e as descobertas com pelo menos meio ano de horário): o calendário acaba só
# porque ninguém renovou o ficheiro (13 redes acabavam a 31/12/2026: metros de Lisboa e do Porto, Guimarães, Barreiro, Cávado…).
# Com 21 dias, essas cidades ficavam sem nenhum autocarro a 22/1 se o operador se atrasasse. Vale mais o último horário, com o
# aviso «podem estar desatualizados» que a app já mostra, do que uma cidade vazia. Uma rede de verão continua a acabar.
PONTE_ANUAL_DIAS = 400

ROUTE_TYPE_MODE = {0: "Elétrico", 1: "Metro", 2: "Comboio", 3: "Autocarro", 4: "Barco",
                   5: "Elétrico", 6: "Teleférico", 7: "Funicular", 11: "Autocarro", 12: "Comboio"}


# ---------------------------------------------------------------------------
# Utilitarios
# ---------------------------------------------------------------------------
def log(msg):
    print(msg, flush=True)


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def norm(text):
    text = unicodedata.normalize("NFKD", text or "")
    text = "".join(c for c in text if not unicodedata.combining(c))
    return text.lower()


# Fontes com credenciais (por URL). Os valores vêm do ambiente e nunca se escrevem em registos nem na base.
CABECALHOS_POR_URL = {}
STCP_ESTATICO = "https://api.stcp.pt:8443/v1/ficheiros/estatico/ficheirozip"
# Cópia do último ficheiro oficial da STCP que veio bem (guardada na cache privada do GitHub Actions, não é publicada).
# A API tem uma quota diária partilhada com o tempo real do servidor: à noite responde 429 e, sem cópia, o Porto voltava
# ao ficheiro do portal aberto (datas até 23/09, sem o horário escolar). Confirmado a 9/11/2026 às 23:49.
STCP_COPIA = os.path.join("fontes", "stcp-oficial.zip")
STCP_COPIA_MAX_DIAS = 400  # entre a cópia e o portal aberto ganha a que tiver o calendário mais recente


PRAZO_MINIMO_S = 300  # prazo de um download inteiro (ou o dobro do timeout, se for maior)


def http_get_full(url, timeout=180, insecure=False):
    cabecalhos = {"User-Agent": UA, "Accept": "*/*"}
    cabecalhos.update(CABECALHOS_POR_URL.get(url, {}))
    req = urllib.request.Request(url, headers=cabecalhos)
    context = ssl._create_unverified_context() if insecure else None  # noqa: S323
    # O timeout do urllib vale por cada leitura: um servidor a pingar bytes devagar prendia o construtor sem fim (21/12/2026:
    # 48 min parado, com os horários do país à espera). O pedido inteiro tem um prazo.
    fim = time.monotonic() + max(2 * timeout, PRAZO_MINIMO_S)
    with urllib.request.urlopen(req, timeout=timeout, context=context) as resp:
        partes = []
        while True:
            parte = resp.read1(1 << 20)
            if not parte:
                break
            partes.append(parte)
            if time.monotonic() > fim:
                raise TimeoutError(f"o servidor está demasiado lento ({sum(map(len, partes)) // 1024} KB em {int(max(2 * timeout, PRAZO_MINIMO_S))} s)")
        corpo = b"".join(partes)
        esperado = resp.headers.get("Content-Length")
        if esperado and esperado.isdigit() and len(corpo) < int(esperado):
            raise ConnectionError(f"ficheiro cortado a meio ({len(corpo)} de {esperado} bytes)")
        return resp.status, corpo, dict(resp.headers)


def http_get(url, timeout=180, insecure=False):
    status, body, _ = http_get_full(url, timeout=timeout, insecure=insecure)
    return status, body


def is_ssl_error(err):
    text = str(err).lower()
    return isinstance(err, ssl.SSLError) or "certificate" in text or "ssl" in text


DADOS_GOV_API = "https://dados.gov.pt/api/1/datasets/{}/"
QUEDA_MAXIMA_VIAGENS = 0.5  # porta de segurança: mais de 50% a menos de viagens do que a versão boa anterior


def slug_dados_gov(valor):
    """Slug ou id do dataset no dados.gov.pt, a partir de um URL, slug ou id. None se não for deste portal."""
    texto = str(valor or "").strip()
    if not texto:
        return None
    if "dados.gov.pt" not in texto:
        if re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{1,120}", texto):
            return texto
        return None
    m = re.search(r"dados\.gov\.pt/(?:s/resources|datasets|pt/datasets|en/datasets|api/1/datasets)/([^/?#]+)", texto)
    if not m or m.group(1) in ("r", "resources"):
        return None
    return m.group(1)


def urls_zip_dados_gov(dataset):
    """URLs ZIP mais recentes do dataset no dados.gov.pt (url do recurso e o atalho «latest»)."""
    _, txt = http_get(DADOS_GOV_API.format(dataset), timeout=60)
    dados = json.loads(txt)
    recursos = []
    for x in dados.get("resources") or []:
        url = str(x.get("url") or "")
        latest = str(x.get("latest") or "")
        fmt = str(x.get("format") or "").lower()
        mime = str(x.get("mime") or "").lower()
        titulo = str(x.get("title") or "").lower()
        parece_zip = (url.lower().endswith(".zip") or latest.lower().endswith(".zip")
                      or fmt == "zip" or "zip" in mime or titulo.endswith(".zip"))
        if parece_zip:
            recursos.append(x)
    recursos.sort(key=lambda x: x.get("last_modified") or "", reverse=True)
    out = []
    for x in recursos:
        for u in (x.get("url"), x.get("latest")):
            if u and u not in [p[0] for p in out]:
                out.append((u, (x.get("last_modified") or "")[:10] or None))
    return out


def ligado_a_dados_gov(feed, url=None):
    """O feed está no dados.gov.pt ou aponta para um dataset desse portal."""
    if feed.get("dados_gov"):
        return True
    return any(slug_dados_gov(x) and "dados.gov.pt" in str(x or "")
               for x in (url, feed.get("url"), feed.get("mirror")))


def recuperar_urls_dados_gov(feed, url_falhada, ja_vistos):
    """Quando um ZIP do dados.gov.pt falha (404 ou outro erro), pergunta à API o URL atual."""
    if not ligado_a_dados_gov(feed, url_falhada):
        return []
    slugs = []
    if feed.get("dados_gov"):
        s = slug_dados_gov(feed["dados_gov"]) or str(feed["dados_gov"]).strip()
        if s:
            slugs.append(s)
    for v in (url_falhada, feed.get("url"), feed.get("mirror")):
        if v and "dados.gov.pt" in str(v):
            s = slug_dados_gov(v)
            if s and s not in slugs:
                slugs.append(s)
    novas = []
    for slug in slugs:
        try:
            for u, _dia in urls_zip_dados_gov(slug):
                if u not in ja_vistos and u != url_falhada and u not in novas:
                    novas.append(u)
        except Exception as err:  # noqa: BLE001
            log(f"  {feed.get('id')}: dados.gov.pt indisponível ao recuperar {slug} ({str(err)[:100]})")
    return novas


def download_zip(url):
    """Descarrega e valida um ZIP. Devolve (bytes, http_status, duracao_ms, data_do_ficheiro)."""
    t0 = time.time()
    last_err = None
    insecure = False
    for attempt in range(3):
        try:
            status, body, headers = http_get_full(url, insecure=insecure)
            if len(body) > MAX_ZIP_BYTES:
                raise ValueError(f"ficheiro demasiado grande ({len(body) // 1048576} MB)")
            if len(body) == 0:
                raise ValueError("o ficheiro está vazio (0 bytes)")
            if body[:2] != b"PK":
                raise ValueError("o servidor devolveu uma página em vez de um ficheiro ZIP")
            file_day = None
            modified = headers.get("Last-Modified") or headers.get("last-modified")
            if modified:
                try:
                    file_day = email.utils.parsedate_to_datetime(modified).date().isoformat()
                except (TypeError, ValueError):
                    file_day = None
            if url == STCP_ESTATICO:
                guardar_copia_stcp(body)
            return body, status, int((time.time() - t0) * 1000), file_day
        except Exception as err:  # noqa: BLE001
            last_err = err
            if is_ssl_error(err) and not insecure:
                # Certificado do servidor mal configurado: são dados públicos, tenta sem verificação.
                insecure = True
                continue
            time.sleep(3 * (attempt + 1))
    if url == STCP_ESTATICO:
        copia = ler_copia_stcp()
        if copia:
            body, dia = copia
            log(f"  stcp: API oficial falhou ({last_err}); a usar a cópia do ficheiro oficial de {dia}")
            return body, 200, int((time.time() - t0) * 1000), dia
    raise RuntimeError(str(last_err))


def guardar_copia_stcp(body):
    """Guarda o ficheiro oficial da STCP que acabou de chegar bem (para os dias em que a API recusa)."""
    try:
        os.makedirs(os.path.dirname(STCP_COPIA), exist_ok=True)
        with open(STCP_COPIA + ".novo", "wb") as f:
            f.write(body)
        os.replace(STCP_COPIA + ".novo", STCP_COPIA)
        with open(os.path.join(os.path.dirname(STCP_COPIA), ".stcp-atualizada"), "w") as f:
            f.write(now_iso())
    except OSError as err:
        log(f"  stcp: não deu para guardar a cópia ({err})")


def ler_copia_stcp(hoje=None):
    """(bytes, dia AAAA-MM-DD) da cópia do ficheiro oficial, se existir, for um ZIP e tiver no máximo STCP_COPIA_MAX_DIAS."""
    try:
        if not os.path.exists(STCP_COPIA):
            return None
        dia = datetime.datetime.fromtimestamp(os.path.getmtime(STCP_COPIA), datetime.timezone.utc).date()
        hoje = hoje or datetime.datetime.now(datetime.timezone.utc).date()
        if (hoje - dia).days > STCP_COPIA_MAX_DIAS:
            log(f"  stcp: cópia do ficheiro oficial de {dia} é antiga demais; não se usa")
            return None
        with open(STCP_COPIA, "rb") as f:
            body = f.read()
        if body[:2] != b"PK":
            return None
        return body, dia.isoformat()
    except OSError:
        return None


def secs(value):
    value = (value or "").strip()
    if not value:
        return None
    parts = value.split(":")
    if len(parts) < 2:
        return None
    try:
        return int(parts[0]) * 3600 + int(parts[1]) * 60 + (int(parts[2]) if len(parts) > 2 and parts[2] else 0)
    except ValueError:
        return None


def to_int(value, default=0):
    try:
        return int(float((value or "").strip()))
    except ValueError:
        return default


def to_float(value):
    try:
        f = float((value or "").strip())
        return f if f == f else None
    except ValueError:
        return None


def ymd_to_iso(ymd):
    if ymd and len(ymd) == 8 and ymd.isdigit():
        return f"{ymd[:4]}-{ymd[4:6]}-{ymd[6:]}"
    return None


def estado_validade(valid_until, hoje):
    """Devolve (estado, dias) para o manifest: caducado, a_caducar, ok ou desconhecido."""
    if not valid_until:
        return "desconhecido", None
    try:
        fim = datetime.date.fromisoformat(str(valid_until)[:10])
    except ValueError:
        return "desconhecido", None
    dias = (fim - hoje).days
    if dias < 0:
        return "caducado", dias
    if dias <= AVISO_DIAS:
        return "a_caducar", dias
    return "ok", dias


# ---------------------------------------------------------------------------
# Esquema (copia exata de src/server/db/gtfsDatabase.ts)
# ---------------------------------------------------------------------------
SCHEMA_TABLES = """
CREATE TABLE IF NOT EXISTS feeds (
  id TEXT PRIMARY KEY, operator_name TEXT NOT NULL, mode TEXT NOT NULL, feed_type TEXT NOT NULL,
  source_origin TEXT NOT NULL, url TEXT NOT NULL, latest_url TEXT, license_url TEXT, auth_type TEXT,
  auth_key TEXT, etag TEXT, last_modified TEXT, status TEXT NOT NULL, progress TEXT,
  lines_count INTEGER DEFAULT 0, stops_count INTEGER DEFAULT 0, trips_count INTEGER DEFAULT 0,
  valid_from TEXT, valid_until TEXT, realtime_entities TEXT DEFAULT 'Nenhum', last_ok TEXT,
  last_error TEXT, last_fetch_at TEXT
);
CREATE TABLE IF NOT EXISTS fetch_logs (
  id INTEGER PRIMARY KEY AUTOINCREMENT, feed_id TEXT NOT NULL, url TEXT NOT NULL, http_status INTEGER,
  bytes INTEGER DEFAULT 0, duration_ms INTEGER DEFAULT 0, timestamp TEXT NOT NULL, message TEXT,
  error_details TEXT
);
CREATE TABLE IF NOT EXISTS stops (
  stop_id TEXT PRIMARY KEY, feed_id TEXT NOT NULL, stop_name TEXT NOT NULL, stop_lat REAL,
  stop_lon REAL, zone_id TEXT, parent_station TEXT, location_type INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS routes (
  route_id TEXT PRIMARY KEY, feed_id TEXT NOT NULL, route_short_name TEXT, route_long_name TEXT,
  route_type INTEGER DEFAULT 3, route_color TEXT
);
CREATE TABLE IF NOT EXISTS trips (
  trip_id TEXT PRIMARY KEY, feed_id TEXT NOT NULL, route_id TEXT NOT NULL, service_id TEXT,
  trip_headsign TEXT, direction_id INTEGER DEFAULT 0, shape_id TEXT
);
-- Desenho do percurso de cada viagem (shapes.txt dos horários oficiais), simplificado e em polilinha codificada
-- (precisão 6, como o formato do Google). A app desenha a linha por aqui, pela estrada, e não em reta entre paragens.
CREATE TABLE IF NOT EXISTS shapes (
  shape_id TEXT PRIMARY KEY, feed_id TEXT NOT NULL, pontos TEXT NOT NULL
);
-- Desenho de uma linha sem viagens na base (UNIR): um por linha e sentido, feito pelo mapa de estradas (ver auditoria/estradas.py)
CREATE TABLE IF NOT EXISTS route_shapes (
  route_id TEXT NOT NULL, direction_id INTEGER NOT NULL DEFAULT 0, shape_id TEXT NOT NULL,
  PRIMARY KEY (route_id, direction_id)
);
CREATE TABLE IF NOT EXISTS stop_times (
  id INTEGER PRIMARY KEY AUTOINCREMENT, feed_id TEXT NOT NULL, trip_id TEXT NOT NULL,
  stop_id TEXT NOT NULL, arrival_secs INTEGER, departure_secs INTEGER, stop_sequence INTEGER,
  pickup_type INTEGER DEFAULT 0, drop_off_type INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS calendar (
  feed_id TEXT NOT NULL, service_id TEXT NOT NULL, monday INTEGER NOT NULL, tuesday INTEGER NOT NULL,
  wednesday INTEGER NOT NULL, thursday INTEGER NOT NULL, friday INTEGER NOT NULL,
  saturday INTEGER NOT NULL, sunday INTEGER NOT NULL, start_date TEXT NOT NULL, end_date TEXT NOT NULL,
  PRIMARY KEY (feed_id, service_id)
);
CREATE TABLE IF NOT EXISTS calendar_dates (
  feed_id TEXT NOT NULL, service_id TEXT NOT NULL, date TEXT NOT NULL, exception_type INTEGER NOT NULL,
  PRIMARY KEY (feed_id, service_id, date)
);
CREATE TABLE IF NOT EXISTS frequencies (
  id INTEGER PRIMARY KEY AUTOINCREMENT, feed_id TEXT NOT NULL, trip_id TEXT NOT NULL,
  start_time_secs INTEGER NOT NULL, end_time_secs INTEGER NOT NULL, headway_secs INTEGER NOT NULL,
  exact_times INTEGER DEFAULT 0
);
CREATE TABLE IF NOT EXISTS app_state (key TEXT PRIMARY KEY, value TEXT);
-- Linhas que passam em cada paragem, para operadores sem horários na base (ex.: UNIR, cujos
-- horários a app vai buscar à AMP a partir do telemóvel). direction_id e stop_sequence quando há.
CREATE TABLE IF NOT EXISTS stop_routes (
  feed_id TEXT NOT NULL, stop_id TEXT NOT NULL, route_id TEXT NOT NULL, direction_id INTEGER DEFAULT 0,
  stop_sequence INTEGER, PRIMARY KEY (stop_id, route_id, direction_id)
);
"""

SCHEMA_INDEXES = """
CREATE INDEX IF NOT EXISTS idx_fetch_logs_timestamp ON fetch_logs (timestamp DESC);
CREATE INDEX IF NOT EXISTS idx_fetch_logs_feed ON fetch_logs (feed_id);
CREATE INDEX IF NOT EXISTS idx_stops_feed ON stops (feed_id);
CREATE INDEX IF NOT EXISTS idx_stops_name ON stops (stop_name);
CREATE INDEX IF NOT EXISTS idx_stops_coords ON stops (stop_lat, stop_lon);
CREATE INDEX IF NOT EXISTS idx_stops_parent ON stops (parent_station);
CREATE INDEX IF NOT EXISTS idx_routes_feed ON routes (feed_id);
CREATE INDEX IF NOT EXISTS idx_trips_route ON trips (route_id);
CREATE INDEX IF NOT EXISTS idx_shapes_feed ON shapes (feed_id);
CREATE INDEX IF NOT EXISTS idx_trips_feed ON trips (feed_id);
CREATE INDEX IF NOT EXISTS idx_trips_service ON trips (feed_id, service_id);
CREATE INDEX IF NOT EXISTS idx_stop_times_stop ON stop_times (stop_id, departure_secs);
CREATE INDEX IF NOT EXISTS idx_stop_times_trip_seq ON stop_times (trip_id, stop_sequence);
-- A app faz "CREATE INDEX IF NOT EXISTS" destes dois nomes ao abrir a base. Criados lá, ficam sem
-- estatísticas (o ANALYZE só corre aqui), o SQLite passa a usar o índice por feed_id nas consultas
-- por viagem e as partidas ficam ~100x mais lentas (11-28 s para 8 paragens). Também aumentam a
-- base em ~110 MB, que no Cloud Run ocupam RAM. Não fazem falta: idx_stop_times_trip_seq já serve
-- as consultas por viagem. Por isso ocupamos os dois nomes com índices vazios ("WHERE 0"), que o
-- SQLite nunca usa, e a app deixa de os criar.
CREATE INDEX IF NOT EXISTS idx_stop_times_trip ON stop_times (trip_id) WHERE 0;
CREATE INDEX IF NOT EXISTS idx_stop_times_feed ON stop_times (feed_id) WHERE 0;
CREATE INDEX IF NOT EXISTS idx_calendar_lookup ON calendar (feed_id, service_id);
CREATE INDEX IF NOT EXISTS idx_cal_dates_feed_date ON calendar_dates (feed_id, date);
CREATE INDEX IF NOT EXISTS idx_freq_trip ON frequencies (feed_id, trip_id);
CREATE INDEX IF NOT EXISTS idx_stop_routes_route ON stop_routes (route_id, direction_id, stop_sequence);
"""

DATA_TABLES = {
    "stops": "stop_id, feed_id, stop_name, stop_lat, stop_lon, zone_id, parent_station, location_type",
    "routes": "route_id, feed_id, route_short_name, route_long_name, route_type, route_color",
    "trips": "trip_id, feed_id, route_id, service_id, trip_headsign, direction_id, shape_id",
    "shapes": "shape_id, feed_id, pontos",
    "stop_times": "feed_id, trip_id, stop_id, arrival_secs, departure_secs, stop_sequence, pickup_type, drop_off_type",
    "calendar": "feed_id, service_id, monday, tuesday, wednesday, thursday, friday, saturday, sunday, start_date, end_date",
    "calendar_dates": "feed_id, service_id, date, exception_type",
    "frequencies": "feed_id, trip_id, start_time_secs, end_time_secs, headway_secs, exact_times",
}


# ---------------------------------------------------------------------------
# Desenho dos percursos (shapes): simplificar e guardar em polilinha codificada
# ---------------------------------------------------------------------------
PRECISAO_FORMAS = 6          # casas decimais (≈ 0,1 m)
TOLERANCIA_FORMAS_M = 1.5    # a simplificação nunca afasta o desenho mais do que isto da estrada original


def codificar_polilinha(pontos, precisao=PRECISAO_FORMAS):
    """Algoritmo de polilinha codificada do Google, sobre pares (lat, lon)."""
    fator = 10 ** precisao
    out = []
    plat = plon = 0
    for lat, lon in pontos:
        la, lo = int(round(lat * fator)), int(round(lon * fator))
        for v in (la - plat, lo - plon):
            v = ~(v << 1) if v < 0 else (v << 1)
            while v >= 0x20:
                out.append(chr((0x20 | (v & 0x1F)) + 63))
                v >>= 5
            out.append(chr(v + 63))
        plat, plon = la, lo
    return "".join(out)


def descodificar_polilinha(texto, precisao=PRECISAO_FORMAS):
    fator = 10 ** precisao
    pontos = []
    i, lat, lon = 0, 0, 0
    while i < len(texto):
        for eixo in (0, 1):
            resultado, deslocamento = 0, 0
            while True:
                b = ord(texto[i]) - 63
                i += 1
                resultado |= (b & 0x1F) << deslocamento
                deslocamento += 5
                if b < 0x20:
                    break
            delta = ~(resultado >> 1) if resultado & 1 else (resultado >> 1)
            if eixo == 0:
                lat += delta
            else:
                lon += delta
        pontos.append((lat / fator, lon / fator))
    return pontos


def simplificar(pontos, tolerancia_m=TOLERANCIA_FORMAS_M):
    """Douglas-Peucker (sem recursão): tira pontos em linha, guarda as curvas e as pontas."""
    n = len(pontos)
    if n <= 2:
        return list(pontos)
    k = math.cos(math.radians(pontos[0][0])) * 111320.0
    m = 110540.0
    xy = [(lon * k, lat * m) for lat, lon in pontos]
    manter = [False] * n
    manter[0] = manter[-1] = True
    pilha = [(0, n - 1)]
    while pilha:
        i, j = pilha.pop()
        ax, ay = xy[i]
        bx, by = xy[j]
        dx, dy = bx - ax, by - ay
        comp2 = dx * dx + dy * dy
        dmax, idx = -1.0, -1
        for t in range(i + 1, j):
            px, py = xy[t]
            if comp2 == 0:
                d = math.hypot(px - ax, py - ay)
            else:
                u = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / comp2))
                d = math.hypot(px - (ax + u * dx), py - (ay + u * dy))
            if d > dmax:
                dmax, idx = d, t
        if dmax > tolerancia_m:
            manter[idx] = True
            pilha.append((i, idx))
            pilha.append((idx, j))
    return [p for p, mantem in zip(pontos, manter) if mantem]


def chave_padrao(stop_ids):
    """Identifica uma sequência de paragens (a mesma conta no gerador dos desenhos extra, auditoria/estradas.py)."""
    import hashlib
    return hashlib.sha1("|".join(stop_ids).encode("utf-8")).hexdigest()[:16]


def insert_many(conn, table, rows):
    cols = DATA_TABLES[table]
    marks = ", ".join("?" for _ in cols.split(","))
    sql = f"INSERT OR REPLACE INTO {table} ({cols}) VALUES ({marks})"
    batch = []
    total = 0
    for row in rows:
        batch.append(row)
        if len(batch) >= BATCH:
            conn.executemany(sql, batch)
            total += len(batch)
            batch = []
    if batch:
        conn.executemany(sql, batch)
        total += len(batch)
    return total


def log_fetch(conn, feed_id, url, status, size, duration_ms, message, error=None):
    conn.execute(
        "INSERT INTO fetch_logs (feed_id, url, http_status, bytes, duration_ms, timestamp, message, error_details)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (feed_id, url or "", status, size, duration_ms, now_iso(), message, error),
    )


def upsert_feed(conn, row):
    cols = ["id", "operator_name", "mode", "feed_type", "source_origin", "url", "latest_url", "license_url",
            "auth_type", "auth_key", "etag", "last_modified", "status", "progress", "lines_count",
            "stops_count", "trips_count", "valid_from", "valid_until", "realtime_entities", "last_ok",
            "last_error", "last_fetch_at"]
    values = [row.get(c) for c in cols]
    conn.execute(
        f"INSERT OR REPLACE INTO feeds ({', '.join(cols)}) VALUES ({', '.join('?' for _ in cols)})", values
    )


# ---------------------------------------------------------------------------
# Leitura de GTFS
# ---------------------------------------------------------------------------
FUSOS_DE_CA = {"", "Europe/Lisbon", "Portugal", "WET", "Atlantic/Azores", "Atlantic/Madeira"}


def desvio_de_fuso(zf, dia=None):
    """(segundos a somar às horas, fuso) para um ficheiro feito noutro fuso (AUTNA, Porto – Vigo: hora de Espanha). A app mostra sempre a
    hora de Portugal: até 31/12/2026 os autocarros da AUTNA apareciam uma hora depois da verdadeira."""
    import zoneinfo
    fusos = {(r.get("agency_timezone") or "").strip() for r in gtfs_rows(zf, "agency.txt")}
    fora = fusos - FUSOS_DE_CA
    if not fora or fusos & FUSOS_DE_CA - {""}:
        return 0, ""
    fuso, meio_dia = sorted(fora)[0], datetime.datetime.combine(dia or datetime.date.today(), datetime.time(12))
    la, ca = (meio_dia.replace(tzinfo=zoneinfo.ZoneInfo(z)).utcoffset() for z in (fuso, "Europe/Lisbon"))
    return int((ca - la).total_seconds()), fuso


def gtfs_rows(zf, filename):
    target = filename.lower()
    member = None
    for name in zf.namelist():
        if not name.endswith("/") and os.path.basename(name).lower() == target:
            member = name
            break
    if member is None:
        return
    with zf.open(member) as probe:
        start = probe.read(4)
    encoding = "utf-16" if start[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig"
    with zf.open(member) as raw:
        text = io.TextIOWrapper(raw, encoding=encoding, errors="replace", newline="")
        first = text.readline()
        if not first:
            return
        delim = max([",", ";", "\t", "|"], key=first.count)
        if first.count(delim) == 0:
            delim = ","
        reader = csv.reader(itertools.chain([first], text), delimiter=delim)
        try:
            header = [re.sub(r"[^a-z0-9_]", "", h.replace("\ufeff", "").strip().lower().replace(" ", "_"))
                      for h in next(reader)]
        except StopIteration:
            return
        width = len(header)
        for rec in reader:
            if not rec or (len(rec) == 1 and not rec[0].strip()):
                continue
            if len(rec) < width:
                rec = rec + [""] * (width - len(rec))
            yield {header[i]: rec[i].strip() for i in range(width)}


# Dias sem uma linha (o resto da rede anda), pelo route_id do operador: ver ingest_gtfs
DIAS_ESPECIAIS_LINHA = {
    "cam_madeira": {"3-500": {"12-25"}},  # Aerobus: sem viagens no dia de Natal (PDF da SIGA)
    "siga_rodoeste": {"2-380": {"12-26", "01-01"}},  # 380 (80): não circula a 26/12 nem a 1/1 (PDF da Rodoeste)
}

# Dias especiais anunciados pelos operadores fora do GTFS (todos os anos): ver ingest_gtfs
DIAS_ESPECIAIS_OPERADOR = {
    "horarios_funchal": {"12-24": "sabado", "12-25": "nenhum"},  # aviso e PDF dos Horários do Funchal (Natal)
    "siga_rodoeste": {"12-25": "nenhum"},  # PDF de horários da Rodoeste
}


# Dias em que o operador fecha mais cedo ou abre mais tarde (comunicados oficiais; o GTFS dele não o diz). As viagens que
# começam fora da janela não circulam nesse dia. (abre, fecha), hora do dia de serviço; None = sem limite; o 3.º campo,
# opcional, limita a regra às linhas cujo nome bate com a expressão. São datas certas porque as horas mudam de ano para
# ano (o Metro de Lisboa andou até à 1h em 2025); nos anos sem linha aqui a app mostra o aviso geral da quadra.
JANELAS_ESPECIAIS = {
    # metrolisboa.pt, 21/12/2026: fecha às 22h00 de 24/12 e reabre às 08h00 de 25/12
    "metro_lisboa": {"20261224": [(None, "22:00")], "20261225": [("08:00", None)]},
    # Rádio Comercial, 21/12/2026: o Metro do Porto encerra às 21h00 de 24/12 e retoma às 09h00 de 25/12. As últimas partidas
    # costumam ser por volta das 20h00 e as primeiras da Póvoa às 08h30: a janela é a larga, para não esconder nenhuma real
    "metro_porto": {"20261224": [(None, "21:00")], "20261225": [("08:30", None)]},
    # Metro Mondego, 21/12/2026: últimas partidas a 24/12 (suburbanas 20:31, urbanas 21:16); primeiras a 25/12 às 06:30 e 06:50
    "metro_mondego": {"20261224": [(None, "20:32", r"^S\d"), (None, "21:17", r"^U\d")],
                      "20261225": [("06:30", None, r"^S\d"), ("06:50", None, r"^U\d")]},
}


# Horários especiais dos dias festivos, dos avisos oficiais de cada operador (ver festivos.py)
REGRAS_FESTIVOS = festivos.carregar()
LEITURA_FESTIVOS = {"lidas": 0, "por_ler": [], "falhas": []}


def ler_festivos(hoje):
    """Junta às regras conferidas as que se leem hoje nos sites dos operadores (só na construção a sério, não nos testes)."""
    global REGRAS_FESTIVOS
    try:
        lidas, por_ler, falhas = festivos_leitor.ler(hoje, log=log)
        REGRAS_FESTIVOS = festivos_leitor.combinar(festivos.carregar(), lidas)
        cobertos = {(f, d) for r in REGRAS_FESTIVOS for f in r["feeds"] for d in r["dias"] if not r.get("lida")}
        LEITURA_FESTIVOS.update(lidas=len(lidas), falhas=falhas, por_ler=[x for x in por_ler if not all((f, x["dia"]) in cobertos for f in x["feeds"])])
        for r in lidas:
            log(f"  festivos lido: {', '.join(r['feeds'])}{' ' + ','.join(r['operadores']) if r.get('operadores') else ''} {r['dias'][0]}: {r['resumo']} ({r['fonte']})")
        for x in LEITURA_FESTIVOS["por_ler"]:
            log(f"  AVISO festivos: {', '.join(x['feeds'])} {x['dia']}: o aviso tem pormenores que não se leem sozinhos ({x['fonte']})")
    except Exception as e:  # noqa: BLE001
        log(f"AVISO: leitura dos avisos festivos falhou ({str(e)[:160]}); valem só as regras conferidas")


def feriado_nacional(day):
    """Feriados nacionais de Portugal (fixos + Sexta-feira Santa, Páscoa e Corpo de Deus)."""
    if (day.month, day.day) in {(1, 1), (4, 25), (5, 1), (6, 10), (8, 15), (10, 5), (11, 1), (12, 1), (12, 8), (12, 25)}:
        return True
    y = day.year
    a, b, c = y % 19, y // 100, y % 100
    d, e = b // 4, b % 4
    f = (b + 8) // 25
    g = (b - f + 1) // 3
    h = (19 * a + b - d - g + 15) % 30
    i, k = c // 4, c % 4
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    pascoa = datetime.date(y, (h + l - 7 * m + 114) // 31, ((h + l - 7 * m + 114) % 31) + 1)
    return (day - pascoa).days in (-2, 0, 60)


def window_days(today_dt):
    """Lista (AAAAMMDD, dia_da_semana 0=segunda) de ontem até hoje+WINDOW_DAYS."""
    out = []
    for i in range(-1, WINDOW_DAYS + 1):
        d = today_dt + datetime.timedelta(days=i)
        out.append((d.strftime("%Y%m%d"), d.weekday()))
    return out


def unwrap_zip(zip_bytes):
    """Se o GTFS vier dentro de outro ZIP, devolve o ZIP de dentro."""
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as outer:
        names = {os.path.basename(n).lower() for n in outer.namelist()}
        inner = [n for n in outer.namelist() if n.lower().endswith(".zip")]
        if "stops.txt" not in names and inner:
            return outer.read(inner[0])
    return zip_bytes


def calendar_end(zip_bytes):
    """Último dia (AAAAMMDD) com serviço regular no ficheiro, lido só do calendário.
    Feriados soltos no calendar_dates não contam: o ficheiro de abril do Metro do Porto marcava feriados até ao Natal e
    ganhava ao horário de inverno. Conta o último dia em que, nessa semana (o dia e os 6 anteriores), há serviço em pelo
    menos metade dos dias que o ficheiro costuma ter por semana."""
    dias_semana = ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")

    def dia(txt):
        try:
            return datetime.date(int(txt[:4]), int(txt[4:6]), int(txt[6:8]))
        except (ValueError, TypeError):
            return None

    por_servico = {}
    with zipfile.ZipFile(io.BytesIO(unwrap_zip(zip_bytes))) as zf:
        for r in gtfs_rows(zf, "calendar.txt"):
            ini, fim = dia(r.get("start_date") or ""), dia(r.get("end_date") or "")
            if not ini or not fim or fim < ini:
                continue
            ini = max(ini, fim - datetime.timedelta(days=4000))
            semana = [r.get(k) == "1" for k in dias_semana]
            datas = por_servico.setdefault(r.get("service_id") or "", set())
            d = ini
            while d <= fim:
                if semana[d.weekday()]:
                    datas.add(d)
                d += datetime.timedelta(days=1)
        for r in gtfs_rows(zf, "calendar_dates.txt"):
            d = dia(r.get("date") or "")
            if not d:
                continue
            datas = por_servico.setdefault(r.get("service_id") or "", set())
            if to_int(r.get("exception_type"), 1) == 1:
                datas.add(d)
            else:
                datas.discard(d)
    servidos = set().union(*por_servico.values()) if por_servico else set()
    if not servidos:
        return ""
    def na_semana(d):
        return sum(1 for i in range(7) if d - datetime.timedelta(days=i) in servidos)
    contagens = {d: na_semana(d) for d in servidos}
    minimo = max(1, (max(contagens.values()) + 1) // 2)
    return max(d for d, n in contagens.items() if n >= minimo).strftime("%Y%m%d")


def gtfs_na_pagina(html, pagina):
    """Endereço do GTFS (.zip) publicado numa página de horários do operador, ou None."""
    for m in re.finditer(r'href="([^"]+\.zip)"', html or "", re.I):
        href = m.group(1)
        if re.search(r"gtfs|google_transit|transit", href, re.I):
            return urllib.parse.urljoin(pagina, href)
    return None


# Código de variante colado ao fim dos nomes das linhas da CAM: «Boqueirão0I», «BoqueirãoAV», «Ribeira SecaV», «Agua de PenaAC»
# (letra ou número da variante, depois I = ida, V = volta, C = circular). Só se tira depois de minúscula, parêntese, apóstrofo ou
# espaço, ou quando o nome é só o código («0I»).
_CODIGO_VARIANTE = re.compile(r"(?:(?<=[a-zà-ÿ)'\s])|^)\s*[0-9A-Z]?[IVC]$")


def _escrever_csv(zout, nome, linhas):
    """Escreve as linhas (dicionários) num ficheiro do ZIP de saída. Devolve quantas escreveu."""
    n = 0
    with zout.open(nome, "w") as raw:
        txt = io.TextIOWrapper(raw, encoding="utf-8", newline="")
        w = None
        for r in linhas:
            if w is None:
                w = csv.DictWriter(txt, fieldnames=list(r.keys()), extrasaction="ignore")
                w.writeheader()
            w.writerow(r)
            n += 1
        txt.flush()
        txt.detach()
    return n


def tirar_prefixo(zip_bytes, prefixo):
    """Tira um prefixo dos códigos de linha, viagem e serviço («op1_001_0» -> «001_0»): os endereços das páginas e o tempo real usam os do operador."""
    out = io.BytesIO()
    campos = ("route_id", "trip_id", "service_id")
    corta = lambda v: v[len(prefixo):] if v and v.startswith(prefixo) else v
    with zipfile.ZipFile(io.BytesIO(unwrap_zip(zip_bytes))) as zf, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zo:
        for n in zf.namelist():
            if n.endswith(".txt") and os.path.basename(n) in ("routes.txt", "trips.txt", "stop_times.txt", "calendar.txt", "calendar_dates.txt", "frequencies.txt"):
                _escrever_csv(zo, os.path.basename(n), ({k: corta(v) if k in campos else v for k, v in r.items()} for r in gtfs_rows(zf, os.path.basename(n))))
            else:
                zo.writestr(n, zf.read(n))
    return out.getvalue()


def filtrar_agencias(zip_bytes, agencias, juntar_variantes=False, sufixo_variante=False):
    """Fica só com o que é de algumas agências de um GTFS com vários operadores (Rede SIGA, Madeira: Horários do Funchal,
    SIGA Rodoeste e CAM num só ficheiro). Entram as linhas dessas agências, as viagens delas e só as paragens (com a estação-
    -mãe), desenhos e serviços que essas viagens usam. Devolve um ZIP GTFS novo.
    juntar_variantes: as variantes de uma linha (rotas diferentes com o mesmo número) passam a ser uma linha só, com o nome da
    variante com mais viagens de ida; cada viagem mantém o sentido. sufixo_variante: tira o código de variante colado ao fim
    do nome (CAM). Os destinos «Fajã Penedo|via Cabo Girão» ficam «Fajã Penedo via Cabo Girão»."""
    agencias = {str(a) for a in agencias}
    zip_bytes = unwrap_zip(zip_bytes)
    out = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zo:
        rotas = [r for r in gtfs_rows(zf, "routes.txt") if (r.get("agency_id") or "") in agencias and r.get("route_id")]
        ids_rotas = {r["route_id"] for r in rotas}
        viagens = [t for t in gtfs_rows(zf, "trips.txt") if t.get("trip_id") and t.get("route_id") in ids_rotas]
        nova_rota = {r["route_id"]: r["route_id"] for r in rotas}
        if juntar_variantes:
            contagem = {}  # route_id -> [viagens de ida, viagens no total]
            for t in viagens:
                c = contagem.setdefault(t["route_id"], [0, 0])
                c[1] += 1
                if to_int(t.get("direction_id"), 0) == 0:
                    c[0] += 1
            grupos = {}
            for r in rotas:
                if r["route_id"] in contagem:  # linhas sem viagens não entram
                    numero = (r.get("route_short_name") or "").strip() or r["route_id"]
                    grupos.setdefault((r.get("agency_id") or "", numero), []).append(r)
            juntas = []
            def nome_limpo(r):
                nome = re.sub(r"\s+", " ", r.get("route_long_name") or "").strip()
                return _CODIGO_VARIANTE.sub("", nome).strip() if sufixo_variante else nome
            for (ag, numero), lista in grupos.items():
                # A variante com mais viagens de ida (depois, no total) que tenha nome: há variantes cujo nome é só o código
                melhor = max(lista, key=lambda r: (bool(nome_limpo(r)), *contagem[r["route_id"]]))
                nova = dict(melhor)
                nova["route_id"] = f"{ag}-{numero}" if ag else numero
                nova["route_long_name"] = nome_limpo(melhor)
                for r in lista:
                    nova_rota[r["route_id"]] = nova["route_id"]
                juntas.append(nova)
            rotas = juntas
        servicos, formas, ids_viagens = set(), set(), set()
        for t in viagens:
            t["route_id"] = nova_rota[t["route_id"]]
            if t.get("trip_headsign"):
                t["trip_headsign"] = re.sub(r"\s*\|\s*", " ", t["trip_headsign"]).strip()
            ids_viagens.add(t["trip_id"])
            if t.get("service_id"):
                servicos.add(t["service_id"])
            if t.get("shape_id"):
                formas.add(t["shape_id"])
        _escrever_csv(zo, "routes.txt", rotas)
        _escrever_csv(zo, "trips.txt", viagens)
        usadas = set()

        def horarios():
            for r in gtfs_rows(zf, "stop_times.txt"):
                if r.get("trip_id") in ids_viagens:
                    usadas.add(r.get("stop_id"))
                    yield r
        _escrever_csv(zo, "stop_times.txt", horarios())
        paragens = list(gtfs_rows(zf, "stops.txt"))
        maes = {p.get("parent_station") for p in paragens if p.get("stop_id") in usadas and p.get("parent_station")}
        _escrever_csv(zo, "stops.txt", (p for p in paragens if p.get("stop_id") in usadas or p.get("stop_id") in maes))
        _escrever_csv(zo, "shapes.txt", (r for r in gtfs_rows(zf, "shapes.txt") if r.get("shape_id") in formas))
        _escrever_csv(zo, "calendar.txt", (r for r in gtfs_rows(zf, "calendar.txt") if r.get("service_id") in servicos))
        _escrever_csv(zo, "calendar_dates.txt", (r for r in gtfs_rows(zf, "calendar_dates.txt") if r.get("service_id") in servicos))
        _escrever_csv(zo, "frequencies.txt", (r for r in gtfs_rows(zf, "frequencies.txt") if r.get("trip_id") in ids_viagens))
        _escrever_csv(zo, "agency.txt", (r for r in gtfs_rows(zf, "agency.txt") if (r.get("agency_id") or "") in agencias))
        _escrever_csv(zo, "feed_info.txt", gtfs_rows(zf, "feed_info.txt"))
    return out.getvalue()


RE_LINHA_COR = re.compile(r"^\s*linha\s+(\S.{0,15}?)\s*$", re.IGNORECASE)


def nome_curto_sem_numero(rid, longo):
    """Linha sem número no ficheiro do operador (route_short_name vazio). Ficava com o route_id, e a app mostrava
    «0001» e «0002» em Tavira (Linha Azul, Linha Vermelha), o mesmo em Olhão e no Apanha-me! (Linha Amarela, Linha
    Roxa...). Quem anda nelas conhece-as pela cor: «Linha Azul» passa a «Azul». Nomes que não são «Linha <curto>»
    continuam com o route_id, como antes."""
    m = RE_LINHA_COR.match(longo or "")
    return m.group(1) if m else rid


def servicos_do_dia(ymd, wd, cal, adds, removes):
    on = {sid for sid, (days, start, end) in cal.items() if start <= ymd <= end and days[wd]}
    return (on | adds.get(ymd, set())) - removes.get(ymd, set())


def primeiras_partidas(zf):
    """{viagem: segundos da primeira partida} de stop_times.txt."""
    ini = {}
    for r in gtfs_rows(zf, "stop_times.txt"):
        tid, dep = r.get("trip_id"), secs(r.get("departure_time") or r.get("arrival_time"))
        if tid and dep is not None and dep < ini.get(tid, 1 << 30):
            ini[tid] = dep
    return ini


def viagens_fora_da_janela(zf, feed_id, today_dt, cal, adds, removes, cal_dates, svc_trips, remap_servico):
    """JANELAS_ESPECIAIS: as viagens que começam antes de abrir ou depois de fechar passam para uma cópia do serviço sem
    esse dia (as outras não mudam). Devolve {viagem: serviço novo} e acrescenta as cópias ao calendário."""
    hoje = today_dt.strftime("%Y%m%d")
    regras = {ymd: r for ymd, r in JANELAS_ESPECIAIS.get(feed_id, {}).items() if ymd >= hoje}
    if not regras:
        return {}
    nomes = {r.get("route_id"): f"{r.get('route_short_name') or ''} {r.get('route_long_name') or ''}"
             for r in gtfs_rows(zf, "routes.txt")}
    hhmm = lambda h: int(h[:2]) * 3600 + int(h[3:5]) * 60  # noqa: E731
    ativos = {}
    for ymd in regras:
        wd = datetime.date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8])).weekday()
        ativos[ymd] = servicos_do_dia(ymd, wd, cal, adds, removes)
    ini = primeiras_partidas(zf)
    remap, copias = {}, {}
    for r in gtfs_rows(zf, "trips.txt"):
        tid, rota = r.get("trip_id"), r.get("route_id")
        sid = remap_servico.get((rota, r.get("service_id")), r.get("service_id"))
        if tid not in ini:
            continue
        fora = frozenset(
            ymd for ymd, janelas in regras.items() if sid in ativos[ymd] and any(
                (len(j) < 3 or re.search(j[2], nomes.get(rota, ""), re.I))
                and ((j[0] and ini[tid] < hhmm(j[0])) or (j[1] and ini[tid] >= hhmm(j[1]))) for j in janelas))
        if fora:
            novo = copias.setdefault((sid, fora), f"{sid}~sem{'+'.join(sorted(d[4:] for d in fora))}")
            remap[tid] = novo
            svc_trips[novo] = svc_trips.get(novo, 0) + 1
            svc_trips[sid] = svc_trips.get(sid, 1) - 1
    for (sid, fora), novo in copias.items():
        if sid in cal:
            cal[novo] = list(cal[sid])
        for ymd, conj in adds.items():
            if sid in conj and ymd not in fora:
                conj.add(novo)
                cal_dates.append((feed_id, novo, ymd, 1))
        for ymd, conj in removes.items():
            if sid in conj:
                conj.add(novo)
                cal_dates.append((feed_id, novo, ymd, 2))
        for ymd in fora:
            if novo not in removes.setdefault(ymd, set()):
                removes[ymd].add(novo)
                cal_dates.append((feed_id, novo, ymd, 2))
    return remap


def vespera_copiada(zf, feed_id, today_dt, cal, adds, removes, cal_dates, svc_trips):
    """O horário da véspera de Natal (recolha ao fim da tarde) publicado também nos dias úteis de 28 a 30/12.

    STCP, 21/12/2026: o ficheiro oficial dá a 24, 28, 29, 30 e 31/12 o mesmo serviço, com 92 partidas depois das 20h,
    quando nos dias úteis das mesmas férias (21 a 23/12) são 618. O comunicado só fala da recolha antecipada na véspera.
    Nesses dias vale o serviço de dia útil que estava em vigor antes de 24. Só se aplica quando a véspera tem menos de um
    terço das partidas da noite e até o operador publicar outro serviço para esses dias. O dia 31 fica como ele publica."""
    ano = today_dt.year - (1 if today_dt.month == 1 else 0)
    if not ((today_dt.month, today_dt.day) >= (12, 10)):
        return []
    dia = lambda d: datetime.date(ano, 12, d)  # noqa: E731
    on = lambda d: {x for x in servicos_do_dia(d.strftime("%Y%m%d"), d.weekday(), cal, adds, removes) if svc_trips.get(x)}  # noqa: E731
    vespera = dia(24)
    antes = vespera - datetime.timedelta(days=1)
    while antes.weekday() >= 5:
        antes -= datetime.timedelta(days=1)
    s_vespera, s_antes = on(vespera), on(antes)
    if vespera.weekday() >= 5 or not s_vespera or not s_antes or s_vespera & s_antes:
        return []
    alvos = [d for d in (dia(28), dia(29), dia(30)) if d.weekday() < 5 and d >= today_dt.date() and on(d) == s_vespera]
    if not alvos:
        return []
    ini, noite = primeiras_partidas(zf), {}
    for r in gtfs_rows(zf, "trips.txt"):
        if ini.get(r.get("trip_id"), 0) >= 20 * 3600:
            noite[r.get("service_id")] = noite.get(r.get("service_id"), 0) + 1
    if sum(noite.get(x, 0) for x in s_antes) < 30 or 3 * sum(noite.get(x, 0) for x in s_vespera) >= sum(noite.get(x, 0) for x in s_antes):
        return []
    for d in alvos:
        ymd = d.strftime("%Y%m%d")
        for sid in s_vespera:
            adds.get(ymd, set()).discard(sid)
            removes.setdefault(ymd, set()).add(sid)
        cal_dates[:] = [c for c in cal_dates if not (c[2] == ymd and c[1] in s_vespera)]
        cal_dates.extend((feed_id, sid, ymd, 2) for sid in s_vespera)
        for sid in s_antes:
            adds.setdefault(ymd, set()).add(sid)
            removes.get(ymd, set()).discard(sid)
            cal_dates.append((feed_id, sid, ymd, 1))
    log(f"  {feed_id}: horário da véspera de Natal repetido em {', '.join(str(d) for d in alvos)}; fica o de dia útil")
    return alvos


# Ficheiros que juntam vários operadores, cada um com o seu plano e as suas datas (serviço «[plano][operador]…»)
FEEDS_COM_VARIOS_OPERADORES = ("unirh", "cmh")


def dia_atipico(d):
    """Feriado nacional ou véspera de Natal ou de Ano Novo: horário próprio, nunca o de um dia útil normal."""
    return feriado_nacional(d) or (d.month, d.day) in ((12, 24), (12, 31))


def epoca(ref):
    """True: dia útil normal de aulas; False: das férias escolares; None: não serve de exemplo (fim de semana, feriado, vésperas,
    ou perto da mudança, em que cada operador muda no seu dia: o Barreiro a 14/12, Guimarães a 21/12)."""
    if ref.weekday() >= 5 or dia_atipico(ref):
        return None
    aulas = tuba_barcelos.dia_de_aulas(ref)
    perto = (ref + datetime.timedelta(days=k) for k in (-3, -2, -1, 1, 2, 3))
    return aulas if all(tuba_barcelos.dia_de_aulas(x) == aulas for x in perto if x.weekday() < 5 and not feriado_nacional(x)) else None


def mesma_epoca(dia, ref):
    """`ref` serve de exemplo para `dia` (ambos de aulas ou ambos de férias)? As datas de quase todos os operadores acabam a
    31/12, no meio das férias: repetir o último dia deixava a primeira semana de aulas com o horário das férias (a 25/12/2026 a
    UNIR perdia 1 em cada 4 viagens num dos lotes a partir de 4/1, e o Barreiro ficava em férias só na terça-feira)."""
    return epoca(ref) == tuba_barcelos.dia_de_aulas(dia)


def preencher_por_operador(feed_id, today_dt, adds, removes, cal_dates, svc_trips, active_on):
    """Dias em que UM operador do ficheiro fica sem horário e os outros não. O preenchimento normal só olha para o ficheiro
    inteiro: bastava um operador ter viagens para a falta dos outros passar. A 21/12/2026 a UNIR ficava com 241 viagens no dia
    1/1 em vez de ~2500 (planos até 31/12), a Carris Metropolitana com 4240 a 31/12 em vez de ~20 000, e a Beira Douro
    (Gondomar e Valongo) sem nenhuma viagem nos dias úteis das férias. Vale o dia útil anterior, já da mesma época; ao fim de
    semana, o mesmo dia da semana; num feriado, o domingo. O dia de Natal sem viagens é decisão do operador.
    Devolve {operador: [dias]}. Quando o plano novo for publicado, os dias passam a ter horário e isto deixa de atuar."""
    grupos = {}
    for sid, n in svc_trips.items():
        m = re.match(r"^\[[^\]]*\]\[([^\]]*)\]", sid or "")
        if m and n:
            grupos.setdefault(m.group(1), set()).add(sid)
    dia_ymd = lambda d: d.strftime("%Y%m%d")
    feito = {}
    for op, servicos in sorted(grupos.items()):
        def on(d):
            return {x for x in active_on(dia_ymd(d), d.weekday()) if x in servicos}
        total = lambda ss: sum(svc_trips[x] for x in ss)
        def recuar(d, serve, limite):
            for back in range(1, limite + 1):
                ref = d - datetime.timedelta(days=back)
                if serve(ref):
                    ss = on(ref)
                    if ss:
                        return ss
            return None
        ultimo = max((y for y, ss in adds.items() if ss & servicos), default=None)
        for ymd, wd in window_days(today_dt):
            d = datetime.date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
            # plano acabado há meses (o seguinte por publicar): procura até lá atrás
            alcance = 35 + max(0, (d - datetime.datetime.strptime(ultimo, "%Y%m%d").date()).days) if ultimo else 35
            alcance = min(alcance, PONTE_ANUAL_DIAS + 60)
            ha, feriado = on(d), feriado_nacional(d)
            if feriado:
                if ha or (d.month, d.day) == (12, 25):
                    continue
                ref = recuar(d, lambda x: x.weekday() == 6 and not feriado_nacional(x), alcance)
            elif wd >= 5:
                if ha:
                    continue
                ref = recuar(d, lambda x: x.weekday() == wd and not feriado_nacional(x), alcance)
            else:
                # Até 35 dias: com 5, a Beira Douro (Gaia e Espinho, dias úteis só até 18/12) ficou sem nenhuma viagem nos dias
                # úteis a partir da construção de 24/12/2026, porque a janela já não chegava ao último dia publicado
                # Primeiro um dia da mesma época (aulas ou férias): o mesmo dia da semana e, sem ele, outro dia útil
                longe = max(alcance, PONTE_ANUAL_DIAS)
                ref = (recuar(d, lambda x: x.weekday() == wd and mesma_epoca(d, x), 35)
                       or recuar(d, lambda x: mesma_epoca(d, x), longe)
                       or recuar(d, lambda x: x.weekday() < 5 and not dia_atipico(x), alcance)
                       or recuar(d, lambda x: x.weekday() < 5 and not feriado_nacional(x), alcance))
                # um resto de horário (ex.: 653 viagens de 5872 no último dia do plano) também é um buraco
                if ref and ha and total(ha) >= 0.25 * total(ref):
                    continue
            if not ref or ref == ha:
                continue
            mexidos = ha | ref
            cal_dates[:] = [c for c in cal_dates if not (c[2] == ymd and c[1] in mexidos)]
            for sid in ha - ref:
                adds.get(ymd, set()).discard(sid)
                removes.setdefault(ymd, set()).add(sid)
                cal_dates.append((feed_id, sid, ymd, 2))
            for sid in ref:
                removes.get(ymd, set()).discard(sid)
                adds.setdefault(ymd, set()).add(sid)
                cal_dates.append((feed_id, sid, ymd, 1))
            feito.setdefault(op, []).append(ymd)
    for op, dias in feito.items():
        log(f"  {feed_id}: operador {op} sem horário publicado em {', '.join(ymd_to_iso(x) for x in dias)}; preenchido com o horário mais recente dele")
    return feito


# Preenchimentos por empresa desta construção, para o manifest (só se acrescenta este campo).
DIAS_PREENCHIDOS = []
_RE_EMPRESA_SERVICO = re.compile(r"^\[[^\]]*\]\[([^\]]+)\]")
_RE_FER_DU = re.compile(r"FER_DU|F[EÉ]RIAS", re.I)
_RE_ESC_DU = re.compile(r"ESC_DU|ESCOLAR", re.I)


def empresa_do_servico(sid, agencia=""):
    """Código da empresa: «[plano][YA15B]…» na CM/UNIR, senão a agência da linha, senão o próprio serviço."""
    m = _RE_EMPRESA_SERVICO.match(sid or "")
    if m:
        return m.group(1)
    return agencia or ""


def feriado_ou_encerrado(day, feed_id):
    """Feriado nacional, ou dia em que os avisos oficiais (festivos.json) fecham a rede ou mandam domingo."""
    if feriado_nacional(day):
        return True
    iso = day.isoformat()
    for r in REGRAS_FESTIVOS:
        if feed_id in (r.get("feeds") or []) and iso in (r.get("dias") or []) and r.get("base") in ("nenhum", "domingo"):
            return True
    return False


def preencher_dias_uteis_por_empresa(feed_id, today_dt, adds, removes, cal_dates, svc_trips, active_on,
                                    agencia_servico, preencher_buracos=True, dias_sem_servico=None,
                                    v_from=None, v_until=None):
    """Dia útil (sem feriado) em que uma empresa fica a 0 viagens, embora costume andar à semana.

    A 28–31/12/2026 a área 3 da Carris Metropolitana (YA15B) só tinha ESC_DU a partir de 4/1 e FER_DU
    sem viagens; o resto da CM circulava, o preenchimento do ficheiro inteiro não via o buraco, e a
    ponte só prolonga um plano já acabado. Activa-se o padrão de dia útil não escolar se tiver
    viagens; senão, os serviços do dia útil mais perto (±14 dias): primeiro mais tarde na mesma
    semana, depois mais cedo. Não mexe em feriados, em dias que o operador retirou, nem em redes
    marcadas sem preenchimento. 31/12 não é feriado: se estiver vazio, preenche-se; se o operador
    publicou o serviço da véspera, fica o dele. Os avisos festivos aplicam-se a seguir, na base já
    construída. Devolve [{feed, empresa, dia, copiado_de}]."""
    if not preencher_buracos:
        return [], []
    dias_sem_servico = dias_sem_servico or set()
    grupos = {}
    for sid, n in svc_trips.items():
        emp = empresa_do_servico(sid, agencia_servico.get(sid, ""))
        if not emp:
            emp = feed_id
        grupos.setdefault(emp, set()).add(sid)
    # um ficheiro com uma só empresa sem código: a empresa é o próprio feed
    if len(grupos) == 1 and feed_id in grupos:
        grupos = {feed_id: next(iter(grupos.values()))}

    def ymd_de(d):
        return d.strftime("%Y%m%d")

    def retirado(ymd, servicos):
        """O operador tirou os serviços desta empresa nesse dia e não pôs outros: a decisão é dele."""
        if not servicos:
            return False
        tirou = bool(servicos & removes.get(ymd, set()))
        pos = bool(servicos & adds.get(ymd, set()))
        return tirou and not pos

    def padrao(servicos, rx):
        return {s for s in servicos if rx.search(s or "") and svc_trips.get(s)}

    def dia_do_padrao(servicos_padrao, day):
        """Dia em que estes serviços andaram, o mais perto, para o manifest."""
        melhor, dist = None, 99
        for ymd, conj in adds.items():
            if not (conj & servicos_padrao):
                continue
            try:
                ref = datetime.datetime.strptime(ymd, "%Y%m%d").date()
            except ValueError:
                continue
            dlt = abs((ref - day).days)
            if dlt and dlt < dist:
                melhor, dist = ref, dlt
        return melhor

    # A origem é o calendário publicado: um dia já preenchido não serve de modelo ao seguinte.
    orig_on = {}
    for k in range(-21, 30):
        d = today_dt.date() + datetime.timedelta(days=k)
        orig_on[ymd_de(d)] = set(active_on(ymd_de(d), d.weekday()))

    def on_orig(d, servicos):
        ymd = ymd_de(d)
        if ymd not in orig_on:
            orig_on[ymd] = set(active_on(ymd, d.weekday()))
        return {x for x in orig_on[ymd] if x in servicos and svc_trips.get(x)}

    def viagens_orig(d, servicos):
        return sum(svc_trips[x] for x in on_orig(d, servicos))

    feito, retirados = [], []
    janela = window_days(today_dt)
    for emp, servicos in sorted(grupos.items()):
        uteis_com = 0
        vistos = set()
        for ymd, conj in adds.items():
            if ymd in vistos:
                continue
            try:
                d = datetime.datetime.strptime(ymd, "%Y%m%d").date()
            except ValueError:
                continue
            if d.weekday() < 5 and not feriado_nacional(d) and viagens_orig(d, servicos):
                uteis_com += 1
                vistos.add(ymd)
        # calendário semanal: conta alguns dias úteis à volta de hoje
        if uteis_com < 2:
            for k in range(-21, 22):
                d = today_dt.date() + datetime.timedelta(days=k)
                if d.weekday() < 5 and not feriado_nacional(d) and viagens_orig(d, servicos):
                    uteis_com += 1
                    if uteis_com >= 2:
                        break
        if uteis_com < 2:
            continue  # empresa que não anda à semana (só fins-de-semana, ou um dia solto)
        fer_du, esc_du = padrao(servicos, _RE_FER_DU), padrao(servicos, _RE_ESC_DU)
        for ymd, wd in janela:
            if wd >= 5 or ymd in dias_sem_servico:
                continue
            day = datetime.date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
            if (v_from and ymd < v_from) or (v_until and ymd > v_until):
                continue  # depois do fim das datas vale a ponte, não este preenchimento
            if feriado_ou_encerrado(day, feed_id):
                continue
            if viagens_orig(day, servicos):
                continue
            if retirado(ymd, servicos):
                retirados.append((ymd, servicos))
                continue
            # Dentro das datas, um dia da semana em que a empresa nunca anda (ex.: sem segundas) não se inventa.
            # Preenche-se se o dia está publicado mas oco (serviço sem viagens) ou se o mesmo dia da semana
            # costuma ter viagens ±14 dias (plano novo a 4/1, buraco a 28–31).
            oco = bool(servicos & (orig_on.get(ymd, set()) | removes.get(ymd, set()) | adds.get(ymd, set())))
            mesmo_wd = False
            for delta in range(-14, 15):
                if not delta:
                    continue
                ref = day + datetime.timedelta(days=delta)
                if ref.weekday() == wd and viagens_orig(ref, servicos):
                    mesmo_wd = True
                    break
            if not oco and not mesmo_wd:
                continue
            escolhidos, copiado = None, None
            aulas = tuba_barcelos.dia_de_aulas(day)
            if not aulas and fer_du:
                escolhidos, ref = fer_du, dia_do_padrao(fer_du, day)
                copiado = ymd_to_iso(ymd_de(ref)) if ref else "FER_DU"
            elif aulas and esc_du:
                escolhidos, ref = esc_du, dia_do_padrao(esc_du, day)
                copiado = ymd_to_iso(ymd_de(ref)) if ref else "ESC_DU"
            if not escolhidos:
                refs = []
                for delta in range(-42, 15):
                    if not delta:
                        continue
                    refd = day + datetime.timedelta(days=delta)
                    if refd.weekday() >= 5 or feriado_ou_encerrado(refd, feed_id) or dia_atipico(refd):
                        continue
                    if viagens_orig(refd, servicos):
                        refs.append(refd)
                mesma_semana = lambda r: r.isocalendar()[:2] == day.isocalendar()[:2]
                # Primeiro o período escolar: os planos da UNIR acabam a 31/12/2026 e, a 4/1, copiar o dia 30/12 deixava a Feira, Arouca e
                # São João da Madeira com o horário das férias (688 viagens em vez de 953) já com as aulas a decorrer.
                refs.sort(key=lambda r: (
                    0 if tuba_barcelos.dia_de_aulas(r) == tuba_barcelos.dia_de_aulas(day) else 1,
                    0 if r > day and mesma_semana(r) else (1 if r < day else 2),
                    0 if r.weekday() == day.weekday() else 1,
                    abs((r - day).days),
                ))
                if not refs:
                    continue
                ref = refs[0]
                escolhidos = on_orig(ref, servicos)
                copiado = ref.isoformat()
            if not escolhidos:
                continue
            for sid in escolhidos:
                removes.get(ymd, set()).discard(sid)
                adds.setdefault(ymd, set()).add(sid)
            cal_dates[:] = [c for c in cal_dates if not (c[2] == ymd and c[1] in escolhidos)]
            cal_dates.extend((feed_id, sid, ymd, 1) for sid in sorted(escolhidos))
            rec = {"feed": feed_id, "empresa": emp, "dia": day.isoformat(), "copiado_de": copiado}
            feito.append(rec)
            DIAS_PREENCHIDOS.append(rec)
        if any(r["empresa"] == emp for r in feito):
            dias = [r["dia"] for r in feito if r["empresa"] == emp]
            log(f"  {feed_id}: {emp} sem viagens em {', '.join(dias)}; activado o dia útil mais perto")
    return feito, retirados


def calendar_start(zip_bytes):
    """Primeiro dia (AAAAMMDD) com serviço no ficheiro, ou "" sem calendário."""
    dias = []
    with zipfile.ZipFile(io.BytesIO(unwrap_zip(zip_bytes))) as zf:
        for r in gtfs_rows(zf, "calendar.txt"):
            if any(r.get(k) == "1" for k in ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday")) and r.get("start_date"):
                dias.append(r["start_date"])
        for r in gtfs_rows(zf, "calendar_dates.txt"):
            if r.get("exception_type") == "1" and r.get("date"):
                dias.append(r["date"])
    return min(dias) if dias else ""


def ordenar_ficheiros(got, hoje):
    """[(fim, dia, url, corpo, …)] do melhor para o pior: primeiro os que já começaram (um horário de 2027 publicado em dezembro
    só entra a 1/1) e, desses, o que acaba mais tarde."""
    def comecou(g):
        try:
            return calendar_start(g[3]) <= hoje
        except Exception:  # noqa: BLE001
            return True
    return sorted(got, key=lambda g: (comecou(g), g[0] or "", g[1] or ""), reverse=True)


def ingest_gtfs(conn, feed_id, zip_bytes, today_dt, extend_calendar=False, max_back_days=60, preencher_buracos=True, ponte_dias=None):
    """Grava um GTFS na base de dados (dentro de um SAVEPOINT). Devolve estatisticas."""
    today = today_dt.strftime("%Y%m%d")
    zip_bytes = unwrap_zip(zip_bytes)
    with zipfile.ZipFile(io.BytesIO(zip_bytes)) as zf:
        names = {os.path.basename(n).lower() for n in zf.namelist()}
        missing = [f for f in ("stops.txt", "routes.txt", "trips.txt", "stop_times.txt") if f not in names]
        if missing:
            raise ValueError("ficheiros GTFS em falta: " + ", ".join(missing)
                             + f" (o ZIP tem: {', '.join(sorted(names))[:200]})")

        p = feed_id + ":"
        route_types = {}

        # 1) Calendário primeiro (é pequeno), para saber que serviços funcionam nos próximos dias.
        cal = {}
        for r in gtfs_rows(zf, "calendar.txt"):
            sid = r.get("service_id")
            if not sid:
                continue
            days = tuple(to_int(r.get(k)) for k in
                         ("monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"))
            cal[sid] = [days, r.get("start_date") or "", r.get("end_date") or ""]
        adds, removes, cal_dates = {}, {}, []
        for r in gtfs_rows(zf, "calendar_dates.txt"):
            sid, date = r.get("service_id"), r.get("date")
            if not sid or not date:
                continue
            etype = to_int(r.get("exception_type"), 1)
            cal_dates.append((feed_id, sid, date, etype))
            (adds if etype == 1 else removes).setdefault(date, set()).add(sid)

        all_dates = [v[1] for v in cal.values() if v[1]] + [v[2] for v in cal.values() if v[2]] + list(adds)
        v_from = min(all_dates) if all_dates else None
        v_until = max(all_dates) if all_dates else None
        expired = bool(v_until and v_until < today)

        # Viagens por serviço (trips.txt) e associação de serviços com nomes quase iguais:
        # alguns operadores escrevem o serviço de forma diferente no calendário e nas viagens
        # (ex.: STCP "UTIL ECOLAR:..." no calendário). Sem isto essas viagens nunca ficam ativas.
        svc_trips = {}
        agencia_rota = {r.get("route_id"): r.get("agency_id") or "" for r in gtfs_rows(zf, "routes.txt")}
        agencia_servico = {}
        for r in gtfs_rows(zf, "trips.txt"):
            sid = r.get("service_id")
            if sid:
                svc_trips[sid] = svc_trips.get(sid, 0) + 1
                if r.get("route_id") and sid not in agencia_servico:
                    agencia_servico[sid] = agencia_rota.get(r.get("route_id"), "")
        known = set(cal) | {x for v in adds.values() for x in v} | {x for v in removes.values() for x in v}
        aliases = {}
        if known:
            def _norm(x):
                x = unicodedata.normalize("NFKD", x).encode("ascii", "ignore").decode().upper()
                return re.sub(r"[^A-Z0-9]", "", x)
            known_norm = {k: _norm(k) for k in known}
            for orphan in [x for x in svc_trips if x not in known]:
                on = _norm(orphan)
                scored = sorted(((difflib.SequenceMatcher(None, on, kn).ratio(), k) for k, kn in known_norm.items()),
                                reverse=True)
                best = scored[0]
                second = scored[1][0] if len(scored) > 1 else 0.0
                if best[0] >= 0.88 and best[0] - second >= 0.04:
                    aliases[orphan] = best[1]
        for orphan, target in aliases.items():
            if target in cal:
                cal[orphan] = [cal[target][0], cal[target][1], cal[target][2]]
            for date, sids in adds.items():
                if target in sids:
                    sids.add(orphan)
                    cal_dates.append((feed_id, orphan, date, 1))
            for date, sids in removes.items():
                if target in sids:
                    sids.add(orphan)
                    cal_dates.append((feed_id, orphan, date, 2))
        known_after = known | set(aliases)
        sem_calendario = sorted(((n, x) for x, n in svc_trips.items() if x not in known_after), reverse=True)[:10]

        def active_on(ymd, wd):
            on = {sid for sid, (days, start, end) in cal.items() if start <= ymd <= end and days[wd]}
            on |= adds.get(ymd, set())
            on -= removes.get(ymd, set())
            return on

        # Feriados nacionais que o operador não marca: vale o horário de domingo («domingos e feriados»). A 01/12/2026 a TUB
        # circulava com o horário de domingo (o tempo real só tinha viagens de domingo) e a PAROU mostrava o de dia útil; o
        # mesmo no Metro de Lisboa. Só dentro das datas do operador (fora delas o preenchimento abaixo já usa o domingo),
        # só se ele não pôs nenhuma exceção nesse dia (se pôs, a decisão é dele) e só se tem viagens ao domingo.
        # Se marcou o feriado só a acrescentar o serviço de domingos e feriados, sem tirar o dos dias úteis (Carris,
        # Rodoviária do Lis, Transtejo), ficavam os dois horários juntos (Carris a 01/12/2026: 17 394 viagens, num dia útil
        # 11 413): num feriado com serviços acrescentados saem os do calendário semanal que não andam ao domingo.
        datas_do_operador = set(adds) | set(removes)
        dias_sem_servico = set()

        def feriado_como_dia_util(day):
            """O operador publica o calendário dia a dia e gerou o feriado como um dia útil qualquer: o serviço é, sem tirar
            nem pôr, o dos dias úteis à volta (Metro Mondego a 25/12/2026 e em todos os feriados do ano, quando o horário
            oficial diz «domingos e feriados»). Só sem calendário semanal nesse dia."""
            ymd = day.strftime("%Y%m%d")
            if day.weekday() >= 5 or any(start <= ymd <= end and days[day.weekday()] for days, start, end in cal.values()):
                return False
            no_feriado = {x for x in active_on(ymd, day.weekday()) if svc_trips.get(x)}
            vizinhos = []
            for passo in (-1, 1):
                ref = day + datetime.timedelta(days=passo)
                while ref.weekday() >= 5 or feriado_nacional(ref):
                    ref += datetime.timedelta(days=passo)
                vizinhos.append({x for x in active_on(ref.strftime("%Y%m%d"), ref.weekday()) if svc_trips.get(x)})
            return bool(no_feriado) and all(v == no_feriado for v in vizinhos)

        for ymd, wd in window_days(today_dt):
            if (v_from and ymd < v_from) or (v_until and ymd > v_until):
                continue
            day = datetime.date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
            if not feriado_nacional(day):
                continue
            if not cal and ymd not in adds:
                # Calendário só com datas (Porto Santo Line, AzoresBus, Mobiave): um dia que não está lá é um dia sem serviço. A
                # 25/12/2026 a PAROU mostrava o navio e 138 autocarros em São Miguel, e a 1/1 mais 450 na Mobiave: não há nenhum.
                dias_sem_servico.add(ymd)
                continue
            if ymd in datas_do_operador:
                acrescentados = {x for x in adds.get(ymd, set()) if svc_trips.get(x)}
                if acrescentados:
                    for sid, (days, start, end) in cal.items():
                        if (start <= ymd <= end and days[wd] and not days[6] and sid not in acrescentados
                                and sid not in removes.get(ymd, set())):
                            removes.setdefault(ymd, set()).add(sid)
                            cal_dates.append((feed_id, sid, ymd, 2))
                if not feriado_como_dia_util(day):
                    continue
            domingo = None
            seguinte, anterior = (6 - wd) % 7 or 7, -((wd + 1) % 7 or 7)  # domingos à volta do feriado
            for delta in (seguinte, anterior, seguinte + 7, anterior - 7):
                ref = day + datetime.timedelta(days=delta)
                ref_ymd = ref.strftime("%Y%m%d")
                if ref.weekday() != 6 or feriado_nacional(ref) or (v_from and ref_ymd < v_from) or (v_until and ref_ymd > v_until):
                    continue
                on = {x for x in active_on(ref_ymd, 6) if svc_trips.get(x)}
                if on:
                    domingo = on
                    break
            if not domingo:
                continue
            no_dia = active_on(ymd, wd)
            for sid in no_dia - domingo:
                removes.setdefault(ymd, set()).add(sid)
                cal_dates.append((feed_id, sid, ymd, 2))
            for sid in domingo - no_dia:
                adds.setdefault(ymd, set()).add(sid)
                cal_dates.append((feed_id, sid, ymd, 1))

        # Dias especiais que o operador anuncia fora do GTFS (avisos e PDF oficiais, iguais todos os anos): «nenhum» = não há
        # viagens; «sabado» = vale o horário de sábado. Ex.: Horários do Funchal, Natal de 2026 (24/12 como sábado, 25/12 sem
        # viagens) e Rodoeste (25/12 sem viagens). Achado na auditoria de 16/12/2026.
        especiais = DIAS_ESPECIAIS_OPERADOR.get(feed_id, {})
        for ymd, wd in (window_days(today_dt) if especiais else []):
            regra = especiais.get(f"{ymd[4:6]}-{ymd[6:8]}")
            if not regra:
                continue
            no_dia = active_on(ymd, wd)
            if regra == "nenhum":
                for sid in no_dia:
                    removes.setdefault(ymd, set()).add(sid)
                    cal_dates.append((feed_id, sid, ymd, 2))
                dias_sem_servico.add(ymd)
            elif regra == "sabado":
                day = datetime.date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
                seguinte, anterior = (5 - wd) % 7 or 7, -((wd - 5) % 7 or 7)
                # o sábado normal mais completo à volta (o 26/12 é feriado na Madeira e o operador põe lá o horário de domingo)
                sabado, mais = None, (False, -1)
                for delta in (seguinte, anterior, seguinte + 7, anterior - 7):
                    ref = day + datetime.timedelta(days=delta)
                    if feriado_nacional(ref):
                        continue
                    ref_ymd = ref.strftime("%Y%m%d")
                    on = {x for x in active_on(ref_ymd, 5) if svc_trips.get(x)}
                    # um sábado sem exceções do operador vale mais (o que tem exceções pode ser um feriado regional)
                    n = (ref_ymd not in adds and ref_ymd not in removes, sum(svc_trips[x] for x in on))
                    if on and n > mais:
                        sabado, mais = on, n
                if not sabado:
                    continue
                for sid in no_dia - sabado:
                    removes.setdefault(ymd, set()).add(sid)
                    cal_dates.append((feed_id, sid, ymd, 2))
                for sid in sabado - no_dia:
                    adds.setdefault(ymd, set()).add(sid)
                    removes.get(ymd, set()).discard(sid)
                    cal_dates.append((feed_id, sid, ymd, 1))
                dias_sem_servico.add(ymd)  # já decidido: o preenchimento não lhe mexe

        # Dias da janela em que o operador inteiro não tem serviço publicado (calendário acabado
        # ou com buracos): usa o mesmo dia da semana mais recente que tinha serviço, escolhendo o
        # mais completo de até 4 semanas (evita copiar um feriado). Feeds expirados só são
        # preenchidos se extend_calendar (operadores marcados com calendario_semanal).
        # Ponte: as datas acabam dentro da janela (ou acabaram há pouco) e o operador tinha serviço na última semana antes
        # do fim. Ex.: SMTUC com datas até quinta: sem isto, Coimbra ficava sem autocarros a partir de sexta.
        ponte = False
        if ponte_dias is None:
            try:
                meses = (datetime.datetime.strptime(v_until, "%Y%m%d") - datetime.datetime.strptime(v_from, "%Y%m%d")).days if v_until else 0
            except ValueError:
                meses = 0
            ponte_dias = PONTE_ANUAL_DIAS if meses >= 180 else PONTE_DIAS
        if v_until and not extend_calendar:
            try:
                fim = datetime.date(int(v_until[:4]), int(v_until[4:6]), int(v_until[6:8]))
                hoje_d = today_dt.date()
                if (fim - hoje_d).days <= WINDOW_DAYS and (hoje_d - fim).days <= ponte_dias:
                    dias_com = sum(1 for back in range(7)
                                   if any(svc_trips.get(x) for x in active_on(
                                       (fim - datetime.timedelta(days=back)).strftime("%Y%m%d"),
                                       (fim - datetime.timedelta(days=back)).weekday())))
                    ponte = dias_com >= 3
            except ValueError:
                ponte = False

        def depois_do_fim(ymd):
            return (datetime.date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
                    - datetime.date(int(v_until[:4]), int(v_until[4:6]), int(v_until[6:8]))).days

        dias_preenchidos = []
        anular_remocoes = set()
        # preencher_buracos=False: os dias sem serviço são decisão do operador (Faial ao domingo, Pico em julho e agosto)
        # …mas quando as datas acabam (Pico e Santa Maria a 31/12), a ponte continua o mesmo dia da semana até chegarem as novas
        for ymd, wd in window_days(today_dt):
            if not preencher_buracos and not (ponte and ymd > v_until):
                continue
            if v_from and ymd < v_from:
                continue
            if v_until and ymd > v_until and not extend_calendar and not (ponte and depois_do_fim(ymd) <= ponte_dias + WINDOW_DAYS):
                continue
            if ymd in dias_sem_servico or any(svc_trips.get(x) for x in active_on(ymd, wd)):
                continue
            day = datetime.date(int(ymd[:4]), int(ymd[4:6]), int(ymd[6:8]))
            holiday = feriado_nacional(day)
            if holiday and not (v_until and ymd > v_until):
                # Dentro da validade, um feriado sem serviço é decisão do operador: não se inventa.
                continue
            ref_wd = 6 if holiday else wd  # feriado com calendário acabado: usa o horário de domingo
            first_back = (day.weekday() - ref_wd) % 7 or 7
            candidates = []
            # meses depois do fim, o último dia igual com horário fica para lá de max_back_days
            alcance = max(max_back_days, depois_do_fim(ymd) + 35) if v_until and ymd > v_until else max_back_days
            houve_igual = False  # o ficheiro cobre algum dia normal igual a este, com ou sem viagens?
            for back in range(first_back, alcance + 1, 7):
                ref_day = day - datetime.timedelta(days=back)
                ref_ymd = ref_day.strftime("%Y%m%d")
                if v_from and ref_ymd < v_from:
                    break
                if ref_wd < 5 and dia_atipico(ref_day):
                    continue  # um feriado ou uma véspera nunca serve de exemplo para um dia útil
                houve_igual = houve_igual or not (v_until and ref_ymd > v_until)
                on = {x for x in active_on(ref_ymd, ref_wd) if svc_trips.get(x)}
                if on:
                    candidates.append((sum(svc_trips[x] for x in on), ref_ymd, on))
                    if len(candidates) >= 4:
                        break
            if ref_wd < 5:
                # Um dia da mesma época (aulas ou férias escolares), se o operador as distingue
                def dias_da_epoca(serve):
                    achados = []
                    for back in range(1, max(alcance, PONTE_ANUAL_DIAS) + 1):
                        ref_day = day - datetime.timedelta(days=back)
                        ref_ymd = ref_day.strftime("%Y%m%d")
                        if (v_from and ref_ymd < v_from) or len(achados) >= 4 or (achados and back - achados[0][3] > 35):
                            break
                        if v_until and ref_ymd > v_until or not serve(ref_day):
                            continue
                        on = {x for x in active_on(ref_ymd, ref_day.weekday()) if svc_trips.get(x)}
                        if on:
                            achados.append((sum(svc_trips[x] for x in on), ref_ymd, on, back))
                    return [c[:3] for c in achados]
                iguais = dias_da_epoca(lambda x: x.weekday() == wd and mesma_epoca(day, x))
                if iguais:
                    candidates = iguais
                elif candidates:
                    # nenhum dia da semana igual nessa época: outro dia útil dela, mas só se o horário mudar mesmo com as aulas
                    outros = dias_da_epoca(lambda x: mesma_epoca(day, x))
                    fora = dias_da_epoca(lambda x: epoca(x) == (not tuba_barcelos.dia_de_aulas(day)))
                    if outros and fora and abs(max(outros)[0] - max(fora)[0]) > 0.03 * max(fora)[0]:
                        candidates = outros
            # (redes sem preenchimento, como Santa Maria e o Pico: só se o ficheiro não tiver nenhum dia normal igual; se tiver e
            # vier vazio, é porque nesse dia da semana não há serviço)
            # Dentro das datas, também quando o operador pôs nesse dia um serviço sem viagens (STCP, «UTIL ESCOLAR» em janeiro)
            if ((preencher_buracos or not houve_igual) and not candidates and ref_wd < 5
                    and ((v_until and ymd > v_until) or ymd in adds or ymd in removes)):
                # Depois do fim das datas, um dia útil sem nenhum dia igual com viagens (ex.: STCP, com as segundas-feiras
                # só no serviço escolar, que não tem viagens) usa o dia útil mais recente com viagens. Nunca um fim de
                # semana nem um feriado; dentro das datas do operador não se inventa.
                for back in range(1, alcance + 1):
                    ref_day = day - datetime.timedelta(days=back)
                    ref_ymd = ref_day.strftime("%Y%m%d")
                    if v_from and ref_ymd < v_from:
                        break
                    if ref_day.weekday() >= 5 or dia_atipico(ref_day):
                        continue
                    on = {x for x in active_on(ref_ymd, ref_day.weekday()) if svc_trips.get(x)}
                    if on:
                        candidates.append((sum(svc_trips[x] for x in on), ref_ymd, on))
                        if len(candidates) >= 4:
                            break
            if not candidates:
                continue
            best = max(candidates, key=lambda c: (c[0], c[1]))
            if wd < 5 and not holiday and (ymd in adds or ymd in removes):
                # O operador pôs nesse dia um serviço especial sem viagens: vale o do dia útil anterior, da mesma época. A
                # 24/12/2026 a Carris ficava com o horário escolar de inverno (11 383 viagens) no meio das férias (10 124).
                # Nunca as vésperas de Natal e de Ano Novo, em que a rede recolhe mais cedo: a 22/12/2026 a STCP ficava a 4 e 5/1
                # com o horário de 31/12 (3433 viagens, quase nada à noite) em vez do de dia útil (5314).
                ref_day = day - datetime.timedelta(days=1)
                while ref_day.weekday() >= 5 or feriado_nacional(ref_day) or (ref_day.month, ref_day.day) in ((12, 24), (12, 31)):
                    ref_day -= datetime.timedelta(days=1)
                ref_ymd = ref_day.strftime("%Y%m%d")
                on = {x for x in active_on(ref_ymd, ref_day.weekday()) if svc_trips.get(x)}
                if on and (day - ref_day).days <= 4 and not (v_from and ref_ymd < v_from):
                    best = (sum(svc_trips[x] for x in on), ref_ymd, on)
            for sid in best[2]:
                adds.setdefault(ymd, set()).add(sid)
                cal_dates.append((feed_id, sid, ymd, 1))
                # o operador tirou este serviço nesse dia para pôr um especial sem viagens (Carris, «Vespera de Natal_Util»
                # a 24/12): a remoção ganhava ao preenchimento e o dia ficava sem nenhuma viagem
                if sid in removes.get(ymd, set()):
                    removes[ymd].discard(sid)
                    anular_remocoes.add((sid, ymd))
            dias_preenchidos.append(ymd)
        filled_days = len(dias_preenchidos)
        if anular_remocoes:
            cal_dates[:] = [c for c in cal_dates if not (c[3] == 2 and (c[1], c[2]) in anular_remocoes)]
        extended = filled_days > 0
        if extended:
            expired = False

        # Dias sem uma linha só (o resto da rede anda): as viagens dessa linha passam para uma cópia do serviço sem esse dia.
        # Ex.: Aerobus (CAM 500) sem viagens no dia de Natal; Rodoeste 380 sem viagens a 26/12 e 1/1 (PDF oficiais).
        remap_servico = {}
        regras_linha = DIAS_ESPECIAIS_LINHA.get(feed_id, {})
        if regras_linha:
            rota_servicos = {}
            for r in gtfs_rows(zf, "trips.txt"):
                rt, sid = r.get("route_id"), r.get("service_id")
                if rt in regras_linha and sid:
                    rota_servicos.setdefault(rt, set()).add(sid)
            # o ano todo a partir de hoje (não só a janela): o operador já publica 1/1 e as datas fora da janela também ficam
            dias_janela = [(today_dt + datetime.timedelta(days=i)).strftime("%Y%m%d") for i in range(366)]
            tirar = set()
            for rt, mmdds in regras_linha.items():
                datas = [ymd for ymd in dias_janela if f"{ymd[4:6]}-{ymd[6:8]}" in mmdds]
                if not datas:
                    continue
                for sid in rota_servicos.get(rt, ()):
                    novo = f"{sid}~{rt}"
                    remap_servico[(rt, sid)] = novo
                    if sid in cal:
                        cal[novo] = [cal[sid][0], cal[sid][1], cal[sid][2]]
                    for ymd, conj in adds.items():
                        if sid in conj:
                            conj.add(novo)
                            cal_dates.append((feed_id, novo, ymd, 1))
                    for ymd, conj in removes.items():
                        if sid in conj:
                            conj.add(novo)
                            cal_dates.append((feed_id, novo, ymd, 2))
                    for ymd in datas:
                        adds.get(ymd, set()).discard(novo)
                        tirar.add((novo, ymd))
                        removes.setdefault(ymd, set()).add(novo)
                        cal_dates.append((feed_id, novo, ymd, 2))
                    svc_trips[novo] = svc_trips.get(sid, 0)
            if tirar:
                cal_dates[:] = [c for c in cal_dates if not (c[3] == 1 and (c[1], c[2]) in tirar)]

        preenchidos_empresa, retirados_empresa = preencher_dias_uteis_por_empresa(
            feed_id, today_dt, adds, removes, cal_dates, svc_trips, active_on, agencia_servico,
            preencher_buracos=preencher_buracos, dias_sem_servico=dias_sem_servico,
            v_from=v_from, v_until=v_until)

        if feed_id in FEEDS_COM_VARIOS_OPERADORES:
            preencher_por_operador(feed_id, today_dt, adds, removes, cal_dates, svc_trips, active_on)

        # O operador retirou o dia: o preenchimento por operador não o pode voltar a pôr.
        for ymd, servicos in retirados_empresa:
            for sid in servicos:
                adds.get(ymd, set()).discard(sid)
                removes.setdefault(ymd, set()).add(sid)
            cal_dates[:] = [c for c in cal_dates if not (c[2] == ymd and c[1] in servicos)]
            cal_dates.extend((feed_id, sid, ymd, 2) for sid in sorted(servicos))

        remap_viagem = viagens_fora_da_janela(zf, feed_id, today_dt, cal, adds, removes, cal_dates, svc_trips, remap_servico)
        vespera_copiada(zf, feed_id, today_dt, cal, adds, removes, cal_dates, svc_trips)

        active = None
        if cal or adds:
            active = set()
            for ymd, wd in window_days(today_dt):
                on = {sid for sid, (days, start, end) in cal.items() if start <= ymd <= end and days[wd]}
                on |= adds.get(ymd, set())
                on -= removes.get(ymd, set())
                active |= on
            active |= festivos.servicos_a_guardar(feed_id, REGRAS_FESTIVOS, {y for y, _ in window_days(today_dt)}, active_on)

        kept_trips = set()

        def stops():
            for r in gtfs_rows(zf, "stops.txt"):
                sid = r.get("stop_id")
                if not sid:
                    continue
                parent = r.get("parent_station")
                yield (p + sid, feed_id, r.get("stop_name") or "Paragem", to_float(r.get("stop_lat")),
                       to_float(r.get("stop_lon")), r.get("zone_id") or None,
                       (p + parent) if parent else None, to_int(r.get("location_type"), 0))

        def routes():
            for r in gtfs_rows(zf, "routes.txt"):
                rid = r.get("route_id")
                if not rid:
                    continue
                rtype = to_int(r.get("route_type"), 3)
                route_types[rtype] = route_types.get(rtype, 0) + 1
                color = (r.get("route_color") or "").lstrip("#")
                longo = r.get("route_long_name") or ""
                yield (p + rid, feed_id, (r.get("route_short_name") or "").strip() or nome_curto_sem_numero(rid, longo),
                       longo, rtype, ("#" + color) if color else None)

        shapes_usadas = set()

        def trips():
            for r in gtfs_rows(zf, "trips.txt"):
                tid = r.get("trip_id")
                if not tid:
                    continue
                service = r.get("service_id") or None
                service = remap_servico.get((r.get("route_id"), service), service)
                service = remap_viagem.get(tid, service)
                if active is not None and service not in active:
                    continue
                kept_trips.add(tid)
                forma = r.get("shape_id") or None
                if forma:
                    shapes_usadas.add(forma)
                yield (p + tid, feed_id, p + (r.get("route_id") or ""), service,
                       r.get("trip_headsign") or None, to_int(r.get("direction_id"), 0), (p + forma) if forma else None)

        def shapes():
            # Só os desenhos que as viagens guardadas usam. Os pontos vêm por ordem de shape_pt_sequence.
            if not shapes_usadas:
                return
            por_forma = {}
            for r in gtfs_rows(zf, "shapes.txt"):
                sid = r.get("shape_id")
                if sid not in shapes_usadas:
                    continue
                lat, lon = to_float(r.get("shape_pt_lat")), to_float(r.get("shape_pt_lon"))
                if lat is None or lon is None:
                    continue
                por_forma.setdefault(sid, []).append((to_int(r.get("shape_pt_sequence"), 0), lat, lon))
            for sid, lista in por_forma.items():
                lista.sort(key=lambda x: x[0])
                pontos = [(la, lo) for _, la, lo in lista]
                if len(pontos) < 2:
                    continue
                yield (p + sid, feed_id, codificar_polilinha(simplificar(pontos)))

        desvio, fuso_do_ficheiro = desvio_de_fuso(zf)
        if desvio:
            log(f"  {feed_id}: horas em {fuso_do_ficheiro}, passadas para a hora de Portugal ({desvio // 60:+d} min)")

        def stop_times():
            for r in gtfs_rows(zf, "stop_times.txt"):
                tid = r.get("trip_id")
                sid = r.get("stop_id")
                if not tid or not sid or tid not in kept_trips:
                    continue
                arr = secs(r.get("arrival_time"))
                dep = secs(r.get("departure_time"))
                if dep is None:
                    dep = arr
                if arr is None:
                    arr = dep
                if desvio and dep is not None:
                    arr, dep = max(0, arr + desvio), max(0, dep + desvio)
                yield (feed_id, p + tid, p + sid, arr, dep, to_int(r.get("stop_sequence"), 0),
                       to_int(r.get("pickup_type"), 0), to_int(r.get("drop_off_type"), 0))

        def calendar_rows():
            for sid, (days, start, end) in cal.items():
                yield (feed_id, sid, *days, start, end)

        def frequencies():
            for r in gtfs_rows(zf, "frequencies.txt"):
                tid = r.get("trip_id")
                start = secs(r.get("start_time"))
                end = secs(r.get("end_time"))
                headway = to_int(r.get("headway_secs"), 0)
                if not tid or tid not in kept_trips or start is None or end is None or headway <= 0:
                    continue
                yield (feed_id, p + tid, max(0, start + desvio), max(0, end + desvio), headway, to_int(r.get("exact_times"), 0))

        conn.execute("SAVEPOINT feed")
        try:
            stats = {
                "stops": insert_many(conn, "stops", stops()),
                "routes": insert_many(conn, "routes", routes()),
                "trips": insert_many(conn, "trips", trips()),
                "stop_times": insert_many(conn, "stop_times", stop_times()),
                "shapes": insert_many(conn, "shapes", shapes()),
                "calendar": insert_many(conn, "calendar", calendar_rows()),
                "calendar_dates": insert_many(conn, "calendar_dates", iter(cal_dates)),
                "frequencies": insert_many(conn, "frequencies", frequencies()),
            }
            conn.execute("UPDATE trips SET shape_id = NULL WHERE feed_id = ? AND shape_id IS NOT NULL "
                         "AND shape_id NOT IN (SELECT shape_id FROM shapes WHERE feed_id = ?)", (feed_id, feed_id))
            stats["nomes_de_linha"] = nomes_de_linha_em_falta(conn, feed_id)
            limpar_so_entrar(conn, feed_id)
            if feed_id == "cp":
                stats["linhas_urbanas_cp"] = nomes_linhas_urbanas_cp(conn)
                stats["acentos_cp"] = acentos_cp(conn)
            if stats["stops"] == 0:
                member = next((n for n in zf.namelist() if os.path.basename(n).lower() == "stops.txt"), None)
                head = zf.read(member)[:160] if member else b""
                if b"stop_id" in head:
                    raise ValueError("o operador publicou o ficheiro sem paragens (lista de paragens vazia)")
                raise ValueError(f"o ficheiro não tem paragens (formato não reconhecido; início de stops.txt: {head!r})")
            conn.execute("RELEASE feed")
        except Exception:
            conn.execute("ROLLBACK TO feed")
            conn.execute("RELEASE feed")
            raise

    main_type = max(route_types, key=route_types.get) if route_types else 3
    stats.update({"mode": ROUTE_TYPE_MODE.get(main_type, "Autocarro"), "valid_from": v_from,
                  "valid_until": v_until, "expired": expired, "extended": extended,
                  "filled_days": filled_days, "dias_preenchidos": dias_preenchidos,
                  "dias_preenchidos_empresa": preenchidos_empresa, "past_end": bool(v_until and v_until < today),
                  "aliases": aliases, "sem_calendario": [{"service": x, "viagens": n} for n, x in sem_calendario]})
    return stats


def limpar_so_entrar(conn, feed_id):
    """drop_off_type = 1 é «aqui só se entra»: o planeador não deixa sair nessa paragem. Quando o ficheiro o põe em mais de metade das
    passagens, ou no fim da viagem, é engano de quem o escreveu (ninguém podia sair em lado nenhum) e não conta. Devolve quantas ficam."""
    total, so = conn.execute("SELECT COUNT(*), COALESCE(SUM(drop_off_type = 1), 0) FROM stop_times WHERE feed_id = ?", (feed_id,)).fetchone()
    if not so:
        return 0
    if so > total / 2:
        conn.execute("UPDATE stop_times SET drop_off_type = 0 WHERE feed_id = ?", (feed_id,))
        log(f"  AVISO {feed_id}: {so} de {total} passagens dizem que não se pode sair; ignorado")
        return 0
    conn.execute("""UPDATE stop_times SET drop_off_type = 0 WHERE feed_id = ? AND drop_off_type = 1 AND id IN (
        SELECT id FROM (SELECT id, ROW_NUMBER() OVER (PARTITION BY trip_id ORDER BY stop_sequence DESC) n FROM stop_times WHERE feed_id = ?) WHERE n = 1)""",
                 (feed_id, feed_id))
    log(f"  {feed_id}: {so} de {total} passagens são só para entrar")
    return so


def nomes_de_linha_em_falta(conn, feed_id):
    """Linhas sem nome comprido (vazio ou só «-», como as do Metro do Porto): o nome passa a ser os dois destinos principais
    («Estádio do Dragão – Póvoa de Varzim»: o destino do sentido 1, depois o do sentido 0). Sem isto a app mostrava «-».
    Só quando há dois destinos diferentes.
    Devolve quantas linhas mudaram."""
    vazias = [r[0] for r in conn.execute(
        "SELECT route_id FROM routes WHERE feed_id = ? AND TRIM(COALESCE(route_long_name, ''), ' -–—.') = ''", (feed_id,))]
    mudadas = 0
    for rid in vazias:
        destinos = {}
        for sentido, destino, n in conn.execute(
                "SELECT COALESCE(direction_id, 0), TRIM(trip_headsign), COUNT(*) FROM trips "
                "WHERE feed_id = ? AND route_id = ? AND TRIM(COALESCE(trip_headsign, '')) <> '' "
                "GROUP BY 1, 2 ORDER BY 3 DESC", (feed_id, rid)):
            destinos.setdefault(int(sentido), destino)
        nomes = []
        for sentido in sorted(destinos, reverse=True):
            if destinos[sentido] not in nomes:
                nomes.append(destinos[sentido])
        # Só com dois destinos diferentes (um percurso de ida e volta). Linhas de um só sentido (ex.: CP, uma por
        # origem e destino, que a app agrupa à parte) ficam como estão.
        if len(nomes) >= 2:
            conn.execute("UPDATE routes SET route_long_name = ? WHERE route_id = ?", (" – ".join(nomes[:2]), rid))
            mudadas += 1
    return mudadas


# Comboios urbanos da CP: a CP passou a publicar todas as linhas urbanas só como «U», sem nome (dezembro de 2026).
# A app e as páginas das linhas usam o nome da linha («Linha de Sintra»): sem ele ficava «Urbano» e os endereços antigos
# (/linhas/cp/linha-de-sintra-lisboa-rossio-sintra) davam 404. O nome sai das estações das pontas (route_id «25-A-B»).
# Por ordem: a primeira que tiver uma das estações (Alverca – Sintra e Oriente – Sintra são da Linha de Sintra).
LINHAS_URBANAS_CP = [
    ("Linha de Sintra", ("sintra", "mira sintra - melecas")),
    ("Linha de Cascais", ("cascais", "cais do sodre", "caxias", "sao pedro do estoril", "oeiras")),
    ("Linha do Sado", ("setubal", "praias do sado-a", "barreiro")),
    ("Linha da Azambuja", ("azambuja", "castanheira do ribatejo", "alcantara - terra", "alverca")),
    ("Linha de Braga", ("braga", "famalicao")),
    ("Linha de Guimarães", ("guimaraes",)),
    ("Linha de Marco de Canaveses", ("marco de canaveses", "penafiel", "caide", "valongo")),
    ("Linha de Aveiro", ("aveiro", "ovar", "leca do balio")),
    ("Linha da Figueira da Foz", ("figueira da foz",)),
]


def _sem_acentos(t):
    import unicodedata
    return "".join(c for c in unicodedata.normalize("NFD", str(t or "")) if unicodedata.category(c) != "Mn").lower().strip()


def nomes_linhas_urbanas_cp(conn):
    """Dá às linhas urbanas da CP sem nome («U») o nome da linha. Devolve quantas mudaram."""
    nome_est = {sid: _sem_acentos(n) for sid, n in conn.execute("SELECT stop_id, stop_name FROM stops WHERE feed_id = 'cp'")}
    mudadas = 0
    for rid, curto in conn.execute("SELECT route_id, route_short_name FROM routes WHERE feed_id = 'cp'").fetchall():
        if (curto or "").strip().upper() != "U":
            continue
        partes = rid.split(":", 1)[-1].split("-")
        pontas = {nome_est.get(f"cp:{x}", "") for x in partes[1:3]}
        linha = next((n for n, estacoes in LINHAS_URBANAS_CP if pontas & set(estacoes)), None)
        if not linha:
            # Percurso novo que não está na lista (Coimbra-B – Alfarelos, 24/12/2026): o nome da rede pela zona, nunca um «U» solto
            lat = conn.execute("SELECT AVG(stop_lat) FROM stops WHERE stop_id IN (?, ?)", tuple(f"cp:{x}" for x in (partes + ["", "", ""])[1:3])).fetchone()[0]
            if lat:
                linha = "Urbanos do Porto" if lat > 40.55 else "Urbanos de Coimbra" if lat > 39.6 else "Urbanos de Lisboa"
        if linha:
            conn.execute("UPDATE routes SET route_short_name = ? WHERE route_id = ?", (linha, rid))
            mudadas += 1
    return mudadas


# A CP publica os nomes das estações sem acentos («Porto Sao Bento», «Setubal»). Só palavras sem dúvida.
ACENTOS_CP = dict(x.split("=") for x in (
    "Abraao=Abraão Aguas=Águas Agueda=Águeda Alcacovas=Alcáçovas Alcantara=Alcântara Alcobaca=Alcobaça Alges=Algés "
    "Algueirao=Algueirão Alvaraes=Alvarães Alvaro=Álvaro Ancora=Âncora Antonio=António Apolonia=Apolónia Azemeis=Azeméis "
    "Belem=Belém Benquerencas=Benquerenças Bifurcacao=Bifurcação Braco=Braço Brandao=Brandão Bucaco=Buçaco Cabanoes=Cabanões "
    "Cacem=Cacém Caide=Caíde Campanha=Campanhã Carapecos=Carapeços Carreco=Carreço Chanca=Chança Chao=Chão Coimbroes=Coimbrões "
    "Conceicao=Conceição Cortegaca=Cortegaça Covilha=Covilhã Cucujaes=Cucujães Dao=Dão Durraes=Durrães Escapaes=Escapães "
    "Eulalia=Eulália Evora=Évora Famalicao=Famalicão Fatima=Fátima Ferrao=Ferrão Fundao=Fundão Golega=Golegã Grandola=Grândola "
    "Guimaraes=Guimarães Joao=João Leca=Leça Livracao=Livração Loule=Loulé Lourical=Louriçal Macainhas=Maçainhas "
    "Martinganca=Martingança Mazagao=Mazagão Mea=Meã Meao=Meão Melecas=Meleças Merces=Mercês Midoes=Midões Mirao=Mirão "
    "Mortagua=Mortágua Nazare=Nazaré Numao=Numão Obidos=Óbidos Olhao=Olhão Ourem=Ourém Paco=Paço Pacos=Paços Papizios=Papízios "
    "Pegoes=Pegões Pinhao=Pinhão Poceirao=Poceirão Poco=Poço Povoa=Póvoa Portimao=Portimão Praca=Praça Regua=Régua Rodao=Ródão "
    "Romao=Romão Sacavem=Sacavém Santarem=Santarém Sao=São Seica=Seiça Setubal=Setúbal Simoes=Simões Sodre=Sodré Suzao=Suzão "
    "Valenca=Valença Varao=Varão Vesuvio=Vesúvio").split())


def _acentuar(nome):
    import re
    return re.sub(r"[A-Za-z]+", lambda m: ACENTOS_CP.get(m.group(0), m.group(0)), nome or "")


def acentos_cp(conn):
    """Põe os acentos nos nomes das estações e nos destinos da CP (só nomes escritos sem acentos nenhuns)."""
    n = 0
    for tabela, chave, campo in (("stops", "stop_id", "stop_name"), ("trips", "trip_id", "trip_headsign")):
        for k, v in conn.execute(f"SELECT {chave}, {campo} FROM {tabela} WHERE feed_id = 'cp'").fetchall():
            if v and v.isascii() and _acentuar(v) != v:
                conn.execute(f"UPDATE {tabela} SET {campo} = ? WHERE {chave} = ?", (_acentuar(v), k))
                n += 1
    return n


def delete_feed(conn, feed_id):
    for table in DATA_TABLES:
        conn.execute(f"DELETE FROM {table} WHERE feed_id = ?", (feed_id,))


# ---------------------------------------------------------------------------
# Versao anterior (para reaproveitar operadores que falhem hoje)
# ---------------------------------------------------------------------------
def load_previous():
    repo = os.environ.get("GITHUB_REPOSITORY")
    if not repo:
        return False
    url = f"https://github.com/{repo}/releases/download/dados/{OUT_GZ}"
    try:
        _, body = http_get(url, timeout=300)
        with open(PREV_GZ, "wb") as fh:
            fh.write(body)
        with gzip.open(PREV_GZ, "rb") as src, open(PREV_DB, "wb") as dst:
            shutil.copyfileobj(src, dst)
        check = sqlite3.connect(PREV_DB)
        ok = check.execute("PRAGMA quick_check").fetchone()[0] == "ok"
        check.close()
        log(f"Versão anterior carregada: {'OK' if ok else 'inválida'}")
        return ok
    except Exception as err:  # noqa: BLE001
        log(f"Sem versão anterior ({err}). Primeira execução?")
        return False


def carry_over(conn, feed_id):
    """Copia os dados de ontem deste operador. Devolve a linha 'feeds' antiga ou None."""
    try:
        conn.execute("ATTACH DATABASE ? AS prev", (PREV_DB,))
    except sqlite3.OperationalError:
        pass
    try:
        old = conn.execute("SELECT * FROM prev.feeds WHERE id = ?", (feed_id,)).fetchone()
        if old is None:
            return None
        cols = [d[0] for d in conn.execute("SELECT * FROM prev.feeds LIMIT 0").description]
        old_row = dict(zip(cols, old))
        if not old_row.get("stops_count"):
            return None
        delete_feed(conn, feed_id)
        for table, columns in DATA_TABLES.items():
            # A base de ontem pode ser anterior aos desenhos (shapes): copia só as colunas que ela já tinha
            antigas = {d[1] for d in conn.execute(f"PRAGMA prev.table_info({table})").fetchall()}
            if not antigas:
                continue
            usar = ", ".join(c.strip() for c in columns.split(",") if c.strip() in antigas)
            conn.execute(
                f"INSERT OR REPLACE INTO {table} ({usar}) SELECT {usar} FROM prev.{table} WHERE feed_id = ?",
                (feed_id,),
            )
        return old_row
    except sqlite3.Error as err:
        log(f"  Não foi possível reaproveitar {feed_id}: {err}")
        return None


def estatisticas_anteriores(fid, hoje):
    """Paragens, viagens e viagens em dias úteis da versão anterior publicada, ou None."""
    if not os.path.exists(PREV_DB):
        return None
    prev = None
    try:
        prev = sqlite3.connect(PREV_DB)
        row = prev.execute("SELECT stops_count, trips_count FROM feeds WHERE id = ?", (fid,)).fetchone()
        if not row:
            return None
        uteis = 0
        for k in range(7):
            dia = hoje + datetime.timedelta(days=k)
            if dia.weekday() >= 5 or feriado_nacional(dia):
                continue
            uteis += viagens_ativas(prev, dia).get(fid, 0)
        return {"stops": row[0] or 0, "trips": row[1] or 0, "uteis": uteis}
    except sqlite3.Error:
        return None
    finally:
        if prev is not None:
            prev.close()


def viagens_dias_uteis(conn, fid, hoje):
    """Soma das viagens ativas deste operador nos dias úteis (sem feriado) dos próximos 7 dias."""
    total = 0
    for k in range(7):
        dia = hoje + datetime.timedelta(days=k)
        if dia.weekday() >= 5 or feriado_nacional(dia):
            continue
        total += viagens_ativas(conn, dia).get(fid, 0)
    return total


def motivo_porta_seguranca(conn, feed, stats, today_dt, have_prev):
    """None se o ficheiro novo pode substituir o anterior; senão, o motivo para o recusar."""
    fid = feed["id"]
    if (stats.get("stops") or 0) <= 0:
        return "o ficheiro novo não tem paragens"
    hoje = today_dt.date() if hasattr(today_dt, "date") else today_dt
    ant = estatisticas_anteriores(fid, hoje) if have_prev else None
    viagens = stats.get("trips") or 0
    if viagens <= 0 and not feed.get("sem_preencher") and not (ant and ant["trips"] == 0):
        return "o ficheiro novo não tem viagens"
    if not ant or not ant["stops"]:
        return None
    if ant["trips"] > 0 and viagens < ant["trips"] * QUEDA_MAXIMA_VIAGENS:
        return f"as viagens caíram de {ant['trips']} para {viagens} (mais de 50%)"
    if ant["uteis"] > 0 and viagens_dias_uteis(conn, fid, hoje) == 0:
        return "sem viagens nos dias úteis seguintes, e a versão anterior tinha"
    return None


# ---------------------------------------------------------------------------
# Fontes
# ---------------------------------------------------------------------------
# Última cópia boa do ficheiro de cada operador (cache privada do GitHub Actions). A base de ontem só tem ~2 semanas de viagens:
# se o endereço de um operador deixasse de responder de vez, a cidade ficava vazia ao fim desse tempo sem ninguém mexer.
COPIAS_DIR = os.path.join("fontes", "ultimo")
COPIAS_MAX_BYTES = 150 * 1024 * 1024
COPIAS_ATIVAS = False  # só o construtor a sério (main) as usa: um teste não pode deixar cópias a fingir na pasta
SEM_FONTES = bool(os.environ.get("PAROU_SEM_FONTES"))  # ensaio: nenhum operador responde


def guardar_ultima_copia(fid, body, url, dia):
    if not COPIAS_ATIVAS or not body or len(body) > COPIAS_MAX_BYTES:
        return
    try:
        os.makedirs(COPIAS_DIR, exist_ok=True)
        nome = os.path.join(COPIAS_DIR, re.sub(r"[^A-Za-z0-9_.-]", "_", fid))
        with open(nome + ".novo", "wb") as f:
            f.write(body)
        os.replace(nome + ".novo", nome + ".bin")
        with open(nome + ".json", "w", encoding="utf-8") as f:
            json.dump({"dia": dia.isoformat(), "url": url}, f)
        with open(os.path.join("fontes", ".ultimo-atualizada"), "w") as f:
            f.write(now_iso())
    except OSError as err:
        log(f"  {fid}: não deu para guardar a cópia ({str(err)[:100]})")


def ler_ultima_copia(fid, hoje, max_dias=PONTE_ANUAL_DIAS):
    """(bytes, url, dia) da última cópia boa deste operador, ou None."""
    if not COPIAS_ATIVAS:
        return None
    nome = os.path.join(COPIAS_DIR, re.sub(r"[^A-Za-z0-9_.-]", "_", fid))
    try:
        with open(nome + ".json", encoding="utf-8") as f:
            info = json.load(f)
        dia = datetime.date.fromisoformat(info["dia"])
        if max_dias and (hoje - dia).days > max_dias:
            return None
        with open(nome + ".bin", "rb") as f:
            return f.read(), info["url"], dia
    except (OSError, ValueError, KeyError):
        return None


def load_catalog(hoje=None):
    hoje = hoje or datetime.date.today()
    try:
        try:
            _, body = http_get(MDB_CATALOG, timeout=120)
            if body.count(b"\n") < 100:
                raise ValueError("catálogo vazio")
            guardar_ultima_copia("_catalogo", body, MDB_CATALOG, hoje)
        except Exception as err:  # noqa: BLE001
            # sem o catálogo, as redes que só vêm dele desapareciam todas da app nesse dia
            copia = ler_ultima_copia("_catalogo", hoje, None)
            if not copia:
                raise
            log(f"Catálogo Mobility Database indisponível ({str(err)[:100]}): uso a cópia de {copia[2]}")
            body = copia[0]
        rows = list(csv.DictReader(io.StringIO(body.decode("utf-8", errors="replace"))))
        pt = [r for r in rows if (r.get("location.country_code") or "").upper() == "PT"]
        log(f"Catálogo Mobility Database: {len(pt)} entradas de Portugal")
        return pt
    except Exception as err:  # noqa: BLE001
        log(f"Catálogo Mobility Database indisponível: {err}")
        return []


def catalog_mirror(catalog, keywords, exclude=None):
    for r in catalog:
        if (r.get("data_type") or "").lower() != "gtfs":
            continue
        if (r.get("status") or "").lower() in ("deprecated", "inactive"):
            continue
        name = norm((r.get("provider") or "") + " " + (r.get("name") or ""))
        if exclude and any(x in name for x in exclude):
            continue
        if any(k in name for k in keywords):
            return r.get("urls.latest") or None
    return None


def resource_day(res):
    match = re.search(r"(\d{1,2})[-_.](\d{1,2})[-_.](\d{4})", (res.get("name") or "") + " " + (res.get("url") or ""))
    if match:
        try:
            return datetime.date(int(match.group(3)), int(match.group(2)), int(match.group(1))).isoformat()
        except ValueError:
            pass
    return (res.get("last_modified") or res.get("created") or "")[:10] or None


def resolve_ckan_candidates(api_url, filtro=None):
    """Devolve [(url, dia)] dos ficheiros GTFS do conjunto de dados, do mais recente para o mais antigo."""
    _, body = http_get(api_url, timeout=60)
    resources = json.loads(body)["result"]["resources"]
    out = []
    for res in resources:
        url = res.get("url") or ""
        if filtro and not re.search(filtro, f"{res.get('name') or ''} {url}".lower().replace(".zip", " ")):
            continue
        fmt = (res.get("format") or "").lower()
        if not (url.lower().endswith(".zip") or "zip" in fmt or "gtfs" in fmt or "/download/" in url):
            continue
        out.append((url, resource_day(res)))
    out.sort(key=lambda item: item[1] or "", reverse=True)
    return out[:10]


def discovered_feeds(catalog, seed_urls):
    feeds = []
    for r in catalog:
        if (r.get("data_type") or "").lower() != "gtfs":
            continue
        if (r.get("status") or "").lower() in ("deprecated", "inactive"):
            continue
        if (r.get("urls.authentication_type") or "0") not in ("", "0"):
            continue
        name = norm((r.get("provider") or "") + " " + (r.get("name") or ""))
        if any(k in name for k in DISCOVERY_SKIP):
            continue
        direct = r.get("urls.direct_download") or ""
        latest = r.get("urls.latest") or ""
        if direct in seed_urls:
            continue
        if not (latest or direct):
            continue
        provider = (r.get("provider") or "Operador").strip()
        extra = (r.get("name") or "").strip()
        feeds.append({
            "id": (r.get("id") or "").strip() or norm(provider).replace(" ", "_"),
            "operator_name": f"{provider} ({extra})" if extra and extra.lower() not in provider.lower() else provider,
            "mode": None,
            "url": latest or direct,
            "mirror": direct if latest and direct else None,
            "source_origin": "discovered",
        })
    return feeds


# ---------------------------------------------------------------------------
# Processamento
# ---------------------------------------------------------------------------
def converter_netex(feed, body):
    """NeTEx -> GTFS (netex_gtfs.py). Os eixos da rede (KML) servem para os desenhos das linhas; se não chegarem,
    as linhas ficam desenhadas de paragem a paragem e os horários entram na mesma."""
    kml = None
    if feed.get("desenhos_kml"):
        try:
            _, kml = http_get(feed["desenhos_kml"], timeout=120)
        except Exception as err:  # noqa: BLE001
            # O dados.gov.pt nem sempre responde às máquinas do GitHub (a 22 e 23/12/2026 o metrobus ficou desenhado a direito):
            # usa-se a cópia guardada aqui (redes/, CC BY 4.0, AGIT)
            copia = os.path.join(os.path.dirname(os.path.abspath(__file__)), "redes", os.path.basename(feed["desenhos_kml"]))
            if os.path.exists(copia):
                with open(copia, "rb") as f:
                    kml = f.read()
            log(f"  {feed['id']}: sem a rede para os desenhos ({str(err)[:100]}): "
                + ("uso a cópia guardada" if kml else "linhas de paragem a paragem"))
    gtfs = netex_para_gtfs(body, kml)
    log(f"  {feed['id']}: NeTEx convertido para GTFS ({len(gtfs) // 1024} KB)")
    return gtfs


def ficheiro_na_pasta_drive(pasta, nome):
    """Endereço de download de um ficheiro (pelo nome) numa pasta pública do Google Drive, ou None."""
    _, body = http_get(f"https://drive.google.com/embeddedfolderview?id={pasta}", timeout=60)
    html = body.decode("utf-8", "replace") if isinstance(body, (bytes, bytearray)) else str(body)
    for m in re.finditer(r'href="https://drive\.google\.com/file/d/([A-Za-z0-9_-]{20,})/[^"]*"[\s\S]{0,800}?flip-entry-title">([^<]+)<', html):
        if m.group(2).strip().lower() == nome.lower():
            return f"https://drive.google.com/uc?export=download&id={m.group(1)}"
    return None


MODULOS = {"atlanticoline": atlanticoline, "planos_hub": planos_hub}


def process_feed(conn, feed, today_dt, have_prev):
    fid = feed["id"]
    origin = feed.get("source_origin", "seed")
    candidates = []  # (url, dia_do_ficheiro)
    for api in feed.get("ckan_apis", []):
        try:
            found = resolve_ckan_candidates(api, feed.get("ckan_filtro"))
            log(f"  {fid}: {len(found)} ficheiros no portal ({api.split('/')[2]}), "
                f"mais recente: {found[0][1] if found else '-'}")
            candidates.extend(c for c in found if c[0] not in [x[0] for x in candidates])
            if found:
                break
        except Exception as err:  # noqa: BLE001
            log(f"  {fid}: portal {api.split('/')[2]} indisponível ({err})")
    # Pasta partilhada do Google Drive (Região de Leiria): o ficheiro pelo nome, para continuar a funcionar quando o
    # operador o substitui por um novo (o endereço fixo em «url» fica como reserva)
    if feed.get("drive_pasta") and feed.get("ficheiro"):
        try:
            u = ficheiro_na_pasta_drive(feed["drive_pasta"], feed["ficheiro"])
            if u:
                candidates.insert(0, (u, None))
        except Exception as err:  # noqa: BLE001
            log(f"  {fid}: pasta do Drive indisponível ({err})")
    # Página de horários do operador (Metro do Porto): o GTFS que lá estiver, pelo endereço do link do dia
    if feed.get("pagina_gtfs"):
        try:
            _, html = http_get(feed["pagina_gtfs"], timeout=60)
            u = gtfs_na_pagina(html.decode("utf-8", "replace") if isinstance(html, (bytes, bytearray)) else str(html),
                               feed["pagina_gtfs"])
            if u and u not in [x[0] for x in candidates]:
                candidates.insert(0, (u, None))
            log(f"  {fid}: página do operador -> {u or 'sem GTFS'}")
        except Exception as err:  # noqa: BLE001
            log(f"  {fid}: página do operador indisponível ({err})")
    for u in (feed.get("url"), feed.get("mirror")):
        if u and u not in [x[0] for x in candidates]:
            candidates.append((u, None))
    # O mesmo ficheiro no portal dados.gov.pt, para quando o endereço do operador não responde
    descobertas = {}  # url nova -> url original que falhou
    slugs_iniciais = []
    if feed.get("dados_gov"):
        slugs_iniciais.append(feed["dados_gov"])
    for u in (feed.get("url"), feed.get("mirror")):
        s = slug_dados_gov(u) if u and "dados.gov.pt" in str(u) else None
        if s and s not in slugs_iniciais:
            slugs_iniciais.append(s)
    for slug in slugs_iniciais:
        try:
            for u, dia in urls_zip_dados_gov(slug)[:2]:
                if u not in [x[0] for x in candidates]:
                    candidates.append((u, dia))
                    log(f"  {fid}: dados.gov.pt tem {u}")
        except Exception as err:  # noqa: BLE001
            log(f"  {fid}: dados.gov.pt indisponível ({str(err)[:100]})")
    # STCP: a API oficial (credenciais cedidas à PAROU.PT) tem os horários em vigor, antes dos portais abertos.
    # Entra como mais uma fonte: como o Porto escolhe o ficheiro com o calendário mais recente, ganha sozinha.
    if fid == "stcp" and os.environ.get("STCP_APP_ID") and os.environ.get("STCP_API_KEY"):
        CABECALHOS_POR_URL[STCP_ESTATICO] = {"X-App-Id": os.environ["STCP_APP_ID"], "X-Api-Key": os.environ["STCP_API_KEY"]}
        candidates.insert(0, (STCP_ESTATICO, None))
    urls = [c[0] for c in candidates]
    days = dict(candidates)

    base = {
        "id": fid, "operator_name": feed["operator_name"], "mode": feed.get("mode") or "Autocarro",
        "feed_type": "gtfs", "source_origin": origin, "url": urls[0] if urls else (feed.get("url") or ""),
        "latest_url": feed.get("mirror"), "auth_type": "none", "realtime_entities": "Nenhum",
        "last_fetch_at": now_iso(),
    }

    errors = []
    limit = int(feed.get("calendario_semanal") or 0)

    def attempts():
        """Devolve (url, bytes, status, ms, fim_do_calendario) pela ordem a tentar."""
        formato = feed.get("formato")
        if feed.get("formato") in ("api_azoresbus", "api_eleven"):
            # Horários da API do operador (Eleven Systems: AzoresBus, Mobiave), dia a dia: devolve já o GTFS montado
            rede = feed.get("rede", "azoresbus")
            origem = feed["url"] if feed.get("formato") == "api_azoresbus" else azoresbus.REDES[rede]["pagina"]
            t0 = time.time()
            try:
                # mais 3 dias do que a janela: o último dia da janela nunca fica sem horário (senão parecia «desatualizado»)
                body = azoresbus.descarregar_e_converter(log=log, hoje=today_dt.date(), dias=WINDOW_DAYS + 3, rede=rede)
                yield origem, body, 200, int((time.time() - t0) * 1000), None
                return
            except Exception as err:  # noqa: BLE001
                errors.append(f"{origem} -> {err}")
                log_fetch(conn, fid, origem, 0, 0, 0, "Falha", str(err))
            if feed.get("reserva_formato") == "pdf_acores":
                # reserva: as tabelas transcritas dos PDFs
                t0 = time.time()
                try:
                    body = acores_ilhas.converter(fid, log=log, hoje=today_dt.date(), dias=max(120, WINDOW_DAYS + 3))
                    yield feed["url"], body, 200, int((time.time() - t0) * 1000), None
                except Exception as err:  # noqa: BLE001
                    errors.append(f"{feed['url']} -> {err}")
                    log_fetch(conn, fid, feed["url"], 0, 0, 0, "Falha", str(err))
                return
            if feed.get("reserva_formato"):
                formato = feed["reserva_formato"]       # reserva: os PDFs do operador, mais abaixo
            elif not feed.get("reserva_gtfs"):
                return
            # reserva: o GTFS em feed["url"], pelo caminho normal
        if feed.get("formato") == "pdf_acores":
            # Tabelas dos PDFs do Faial e do Pico (transcritas em acores_ilhas.py): devolve já o GTFS montado
            t0 = time.time()
            try:
                body = acores_ilhas.converter(fid, log=log, hoje=today_dt.date(), dias=max(120, WINDOW_DAYS + 3))
                yield feed["url"], body, 200, int((time.time() - t0) * 1000), None
            except Exception as err:  # noqa: BLE001
                errors.append(f"{feed['url']} -> {err}")
                log_fetch(conn, fid, feed["url"], 0, 0, 0, "Falha", str(err))
            return
        if formato == "pdf_vdl":
            # Horários em PDF (MobiViseuDãoLafões): devolve já o GTFS montado com as paragens do OSM
            t0 = time.time()
            try:
                body = pdf_vdl.descarregar_e_converter(log=log, hoje=today_dt.date(), dias=WINDOW_DAYS + 3,
                                                       rede=feed.get("rede", "vdl"))
                yield feed["url"], body, 200, int((time.time() - t0) * 1000), None
            except Exception as err:  # noqa: BLE001
                errors.append(f"{feed['url']} -> {err}")
                log_fetch(conn, fid, feed["url"], 0, 0, 0, "Falha", str(err))
            return
        if formato == "pdf_rodonorte":
            # Horários em PDF (Mobicab, Urbanos de Vila Real): devolve já o GTFS montado com as paragens do OSM
            t0 = time.time()
            try:
                body = pdf_rodonorte.descarregar_e_converter(feed["rede"], log=log, hoje=today_dt.date(), dias=WINDOW_DAYS + 3)
                yield feed["url"], body, 200, int((time.time() - t0) * 1000), None
            except Exception as err:  # noqa: BLE001
                errors.append(f"{feed['url']} -> {err}")
                log_fetch(conn, fid, feed["url"], 0, 0, 0, "Falha", str(err))
            return
        if feed.get("formato") == "modulo":
            # módulos com o seu próprio leitor: descarregar_e_converter(log, hoje, dias) -> bytes do GTFS
            t0 = time.time()
            try:
                body = MODULOS[feed["modulo"]].descarregar_e_converter(log=log, hoje=today_dt.date(), dias=WINDOW_DAYS + 3,
                                                                       **({"rede": feed["rede"]} if feed.get("rede") else {}))
                yield feed["url"], body, 200, int((time.time() - t0) * 1000), None
                return
            except Exception as err:  # noqa: BLE001
                errors.append(f"{feed['url']} -> {err}")
                log_fetch(conn, fid, feed["url"], 0, 0, 0, "Falha", str(err))
            if feed.get("reserva_formato"):
                formato = feed["reserva_formato"]
            elif not feed.get("reserva_gtfs"):
                return
        if feed.get("formato") == "atlantic_ferries":
            t0 = time.time()
            try:
                body = atlantic_ferries.descarregar_e_converter(log=log, hoje=today_dt.date(), dias=WINDOW_DAYS + 3)
                yield feed["url"], body, 200, int((time.time() - t0) * 1000), None
            except Exception as err:  # noqa: BLE001
                errors.append(f"{feed['url']} -> {err}")
                log_fetch(conn, fid, feed["url"], 0, 0, 0, "Falha", str(err))
            return
        if feed.get("formato") == "porto_santo_line":
            t0 = time.time()
            try:
                body = porto_santo_line.descarregar_e_converter(log=log, hoje=today_dt.date(), dias=370)
                yield feed["url"], body, 200, int((time.time() - t0) * 1000), None
            except Exception as err:  # noqa: BLE001
                errors.append(f"{feed['url']} -> {err}")
                log_fetch(conn, fid, feed["url"], 0, 0, 0, "Falha", str(err))
            return
        if feed.get("formato") == "pdf_tuba":
            # Horários em PDF (TUBA Barcelos): devolve já o GTFS montado sobre as paragens do GTFS antigo
            t0 = time.time()
            try:
                body = tuba_barcelos.descarregar_e_converter(log=log, hoje=today_dt.date(), dias=WINDOW_DAYS + 3)
                yield feed["url"], body, 200, int((time.time() - t0) * 1000), None
            except Exception as err:  # noqa: BLE001
                errors.append(f"{feed['url']} -> {err}")
                log_fetch(conn, fid, feed["url"], 0, 0, 0, "Falha", str(err))
            return
        if formato in ("site_ubirider", "pdf_rodalentejo", "pdf_meio", "pdf_rodest", "stepp", "pdf_transdev", "circuitos", "pdf_altominho"):
            t0 = time.time()
            try:
                if formato == "site_ubirider":
                    body = ubirider.descarregar_e_converter(fid, log=log, hoje=today_dt.date())
                elif feed.get("rede") and formato not in ("pdf_rodalentejo", "pdf_meio", "pdf_altominho"):
                    body = {"pdf_rodest": rodest, "stepp": stepp_horarios, "pdf_transdev": transdev_pdf, "circuitos": circuitos}[formato].descarregar_e_converter(feed["rede"], log=log, hoje=today_dt.date())
                else:
                    body = {"pdf_rodalentejo": rodalentejo, "pdf_meio": meio_tejo, "pdf_altominho": altominho}[formato].descarregar_e_converter(log=log, hoje=today_dt.date())
                yield feed["url"], body, 200, int((time.time() - t0) * 1000), None
            except Exception as err:  # noqa: BLE001
                errors.append(f"{feed['url']} -> {err}")
                log_fetch(conn, fid, feed["url"], 0, 0, 0, "Falha", str(err))
            return
        if feed.get("formato") == "pdf_toma":
            t0 = time.time()
            try:
                body = toma_caldas.descarregar_e_converter(log=log, hoje=today_dt.date())
                yield feed["url"], body, 200, int((time.time() - t0) * 1000), None
            except Exception as err:  # noqa: BLE001
                errors.append(f"{feed['url']} -> {err}")
                log_fetch(conn, fid, feed["url"], 0, 0, 0, "Falha", str(err))
            return
        if feed.get("formato") == "pdf_barraqueiro":
            # Horários em PDF: descarrega a página e os PDFs e devolve já o GTFS convertido
            t0 = time.time()
            try:
                body = barraqueiro_oeste.descarregar_e_converter(log=log, hoje=today_dt.date())
                yield feed["url"], body, 200, int((time.time() - t0) * 1000), None
            except Exception as err:  # noqa: BLE001
                errors.append(f"{feed['url']} -> {err}")
                log_fetch(conn, fid, feed["url"], 0, 0, 0, "Falha", str(err))
            return
        def descarregar_fonte(url, vistos):
            """Descarrega o ZIP; se falhar e o feed estiver no dados.gov.pt, procura o URL novo na API."""
            try:
                return url, download_zip(url)
            except Exception as err:  # noqa: BLE001
                novas = recuperar_urls_dados_gov(feed, url, vistos)
                ultimo = err
                for nova in novas:
                    vistos.add(nova)
                    log(f"  {fid}: {url} falhou ({str(err)[:80]}); dados.gov.pt descobriu {nova}")
                    descobertas[nova] = url
                    try:
                        return nova, download_zip(nova)
                    except Exception as err2:  # noqa: BLE001
                        ultimo = err2
                        errors.append(f"{nova} -> {err2}" if str(nova) not in str(err2) else str(err2))
                        log_fetch(conn, fid, nova, 0, 0, 0, "Falha", str(err2))
                raise ultimo

        if not limit and not feed.get("ckan_todos"):
            hoje_ymd, velhos, vistos = today_dt.strftime("%Y%m%d"), [], set(urls)
            for url in urls:
                try:
                    url, (body, status, ms, _) = descarregar_fonte(url, vistos)
                    # calendário acabado e ainda há outra fonte (o espelho pode ter o ficheiro novo): fica para o fim
                    fim = calendar_end(body) if len(urls) > 1 and feed.get("formato") is None else None
                    if fim and fim < hoje_ymd:
                        log(f"  {fid}: calendário acabou a {ymd_to_iso(fim)} em {url}; a ver as outras fontes")
                        velhos.append((fim, "", url, body, status, ms))
                        continue
                    yield url, body, status, ms, None
                except Exception as err:  # noqa: BLE001
                    errors.append(f"{url} -> {err}" if str(url) not in str(err) else str(err))
                    log_fetch(conn, fid, url, 0, 0, 0, "Falha", str(err))
            for _, _, url, body, status, ms in ordenar_ficheiros(velhos, hoje_ymd):
                yield url, body, status, ms, None
            return
        # Porto: os portais têm ficheiros de vários anos e as datas dos metadados não são fiáveis.
        # Descarrega todos e ordena pelo fim do calendário (o mais recente primeiro).
        got, vistos = [], set(urls)
        for url in urls:
            try:
                url, (body, status, ms, file_day) = descarregar_fonte(url, vistos)
                end = calendar_end(body)
                log(f"  {fid}: calendário até {ymd_to_iso(end) or '?'} <- {url}")
                got.append((end, days.get(url) or file_day or "", url, body, status, ms))
            except Exception as err:  # noqa: BLE001
                errors.append(f"{url} -> {err}" if str(url) not in str(err) else str(err))
                log_fetch(conn, fid, url, 0, 0, 0, "Falha", str(err))
        got = ordenar_ficheiros(got, today_dt.strftime("%Y%m%d"))
        for end, _, url, body, status, ms in got:
            yield url, body, status, ms, end

    de_copia = None

    def com_copia():
        """As fontes do operador e, se nenhuma servir, a última cópia boa que guardámos."""
        nonlocal de_copia
        copia = ler_ultima_copia(fid, today_dt.date())
        for tentativa in (attempts() if not SEM_FONTES else ()):
            # o endereço principal falhou hoje e a cópia dele tem poucos dias: vale mais do que uma reserva, que pode ser antiga
            if (copia and not de_copia and errors and not limit and urls and tentativa[0] != urls[0] and copia[1] == urls[0]
                    and (today_dt.date() - copia[2]).days <= PONTE_DIAS):
                de_copia = copia[2]
                log(f"  {fid}: o endereço principal falhou; uso a cópia guardada a {de_copia}")
                yield copia[1], copia[0], 200, 0, None
                de_copia = None
            yield tentativa
        if feed.get("copia_repo"):  # a cópia que vem no repositório, se for a única ou a mais nova
            aqui, dia_repo = os.path.join(os.path.dirname(os.path.abspath(__file__)), feed["copia_repo"][0]), datetime.date.fromisoformat(feed["copia_repo"][1])
            if os.path.exists(aqui) and (not copia or dia_repo >= copia[2]):
                with open(aqui, "rb") as f:
                    copia = f.read(), feed["url"], dia_repo
        if copia:
            body, url, de_copia = copia
            log(f"  {fid}: nenhuma fonte serviu; uso a cópia guardada a {de_copia}")
            yield url, body, 200, 0, calendar_end(body) if limit and body[:2] == b"PK" else None

    for url, body, status, ms, end in com_copia():
        original = body
        try:
            log_fetch(conn, fid, url, status, len(body), ms, f"Download concluído ({len(body) // 1024} KB)")
            if feed.get("formato") == "netex":
                body = converter_netex(feed, body)
            if feed.get("formato") == "flixbus_pt":
                body = flixbus_pt.converter(body, hoje=today_dt.date(), dias=WINDOW_DAYS + 3, log=log)
            if feed.get("agencias"):
                # Ficheiro com vários operadores (Rede SIGA): fica só com o que é deste
                body = filtrar_agencias(body, feed["agencias"], feed.get("juntar_variantes"), feed.get("sufixo_variante"))
            if feed.get("tirar_prefixo"):
                body = tirar_prefixo(body, feed["tirar_prefixo"])
            delete_feed(conn, fid)
            # Prolonga o horário semanal se as datas do operador passaram há no máximo `limit` dias.
            extend = False
            if limit and end and not feed.get("sem_prolongar"):
                try:
                    end_day = datetime.date(int(end[:4]), int(end[4:6]), int(end[6:8]))
                    extend = (today_dt.date() - end_day).days <= limit
                except ValueError:
                    extend = False
            stats = ingest_gtfs(conn, fid, body, today_dt, extend_calendar=extend,
                                max_back_days=limit if limit else 60,
                                preencher_buracos=not feed.get("sem_preencher"),
                                ponte_dias=-PONTE_ANUAL_DIAS if feed.get("sem_ponte") else PONTE_ANUAL_DIAS if origin == "seed" else None)
            if fid == "stcp":
                # o ficheiro da STCP só traz os autocarros: os elétricos 1, 18 e 22 vêm do site dela
                conn.execute("SAVEPOINT eletricos")
                try:
                    ele = stcp_eletricos.obter(today_dt.date(), log=log)
                    n = stcp_eletricos.gravar(conn, ele, today_dt, ingest_gtfs) if ele else 0
                    conn.execute("RELEASE eletricos")
                    log(f"  stcp: elétricos 1, 18 e 22 juntos ({n} viagens)")
                except Exception as err:  # noqa: BLE001
                    conn.execute("ROLLBACK TO eletricos")
                    conn.execute("RELEASE eletricos")
                    log(f"AVISO: stcp: elétricos por juntar ({str(err)[:140]})")
            if not de_copia:
                motivo = motivo_porta_seguranca(conn, feed, stats, today_dt, have_prev)
                if motivo:
                    raise ValueError(f"porta de segurança: {motivo}")
            note = None
            if stats["extended"] and stats["past_end"]:
                note = (f"O operador não atualizou as datas do calendário (terminam em "
                        f"{ymd_to_iso(stats['valid_until'])}); a usar o horário semanal em vigor.")
            elif stats["extended"]:
                note = ("O operador não atualizou as datas do calendário para alguns dias "
                        f"(sem horário publicado: {', '.join(ymd_to_iso(d) for d in stats['dias_preenchidos'])}); "
                        "a usar o horário semanal mais recente.")
            elif not stats["expired"] and stats["stop_times"] == 0:
                note = f"Sem serviço nos próximos {WINDOW_DAYS} dias."
            if url in descobertas:
                aviso = f"URL original falhou ({descobertas[url]}); dados.gov.pt descobriu {url}"
                note = f"{aviso}. {note}" if note else aviso
                log(f"  {fid}: {aviso}")
            if de_copia:
                note = f"Hoje falhou, mantidos os dados de {de_copia}: " + (" | ".join(errors)[:600] or "sem link")
            elif not stats["expired"] and stats["stop_times"]:
                guardar_ultima_copia(fid, original, url, today_dt.date())
            row = dict(base)
            row.update({
                "url": url, "mode": feed.get("mode") or stats["mode"],
                "status": "horário expirado" if stats["expired"] else "OK", "progress": "OK",
                "lines_count": stats["routes"], "stops_count": stats["stops"], "trips_count": stats["trips"],
                "valid_from": ymd_to_iso(stats["valid_from"]), "valid_until": ymd_to_iso(stats["valid_until"]),
                "last_ok": f"{de_copia}T06:00:00+00:00" if de_copia else now_iso(), "last_error": note,
                "_aliases": stats["aliases"], "_sem_calendario": stats["sem_calendario"],
                "_prolongado": bool(stats["extended"]),
            })
            upsert_feed(conn, row)
            conn.commit()
            flag = " (EXPIRADO)" if stats["expired"] else (" (horário semanal prolongado)" if stats["extended"] else "")
            log(f"  OK  {fid}: {stats['routes']} linhas, {stats['stops']} paragens, "
                f"{stats['trips']} viagens, {stats['stop_times']} horários{flag}")
            return row
        except Exception as err:  # noqa: BLE001
            errors.append(f"{url} -> {err}" if str(url) not in str(err) else str(err))
            log_fetch(conn, fid, url, 0, 0, 0, "Falha", str(err))
            conn.commit()

    message = " | ".join(errors) or "sem link"
    old = carry_over(conn, fid) if have_prev else None
    if old:
        if "porta de segurança" in message:
            old.update({"last_error": f"Hoje falhou a porta de segurança, mantidos os dados de {old.get('last_ok') or 'ontem'}: {message}",
                        "last_fetch_at": now_iso()})
            log(f"  ~~  {fid}: o ficheiro novo não passou a porta de segurança; mantidos os dados anteriores")
        else:
            old.update({"last_error": f"Hoje falhou, mantidos os dados de {old.get('last_ok') or 'ontem'}: {message}",
                        "last_fetch_at": now_iso()})
            log(f"  ~~  {fid}: falhou hoje, mantidos os dados anteriores")
        upsert_feed(conn, old)
        conn.commit()
        return old
    row = dict(base)
    # Ficheiro publicado vazio (só a linha de cabeçalhos): não é um erro da PAROU nem do download, o operador
    # ainda não publicou dados. Fica "SEM DADOS" e passa a ser usado sozinho quando houver horários.
    vazio = bool(errors) and all("lista de paragens vazia" in e for e in errors)
    if vazio:
        row.update({"status": "SEM DADOS", "progress": "SEM DADOS: o operador publicou o ficheiro vazio",
                    "last_error": "O operador publicou o ficheiro sem paragens, linhas nem horários. Quando publicar dados, a PAROU usa-os sozinha."})
        upsert_feed(conn, row)
        conn.commit()
        log(f"  --  {fid}: o operador publicou o ficheiro vazio (sem dados)")
        return row
    row.update({"status": "ERROR", "progress": f"ERROR: {message[:300]}", "last_error": message[:1000]})
    upsert_feed(conn, row)
    conn.commit()
    log(f"  ERRO {fid}: {message[:300]}")
    return row


PRAZO_OPERADOR_S = 480  # os 53 juntos levam uns 12 min: um operador que passe disto está preso


def processar_com_prazo(conn, feed, today_dt, have_prev):
    """process_feed com um prazo por operador. Um site preso só faz perder a atualização desse operador (ficam os horários
    de ontem dele); os outros 52 saem a horas. O alarme repete-se: se o endereço de reserva também prender, sai outra vez."""
    def tocou(_sinal, _quadro):
        raise TimeoutError(f"passou de {PRAZO_OPERADOR_S} s")
    t0, fid = time.time(), feed["id"]
    antigo = signal.signal(signal.SIGALRM, tocou)
    signal.setitimer(signal.ITIMER_REAL, PRAZO_OPERADOR_S, max(PRAZO_OPERADOR_S / 4, 0.2))
    try:
        return process_feed(conn, feed, today_dt, have_prev)
    except TimeoutError as err:
        signal.setitimer(signal.ITIMER_REAL, 0)
        conn.rollback()
        log(f"  AVISO {fid}: {err}; ficam os horários anteriores")
        old = carry_over(conn, fid) if have_prev else None
        if old:
            old.update({"last_error": f"Hoje falhou, mantidos os dados de {old.get('last_ok') or 'ontem'}: {err}", "last_fetch_at": now_iso()})
            upsert_feed(conn, old)
            conn.commit()
            return old
        return {"id": fid, "operator_name": feed.get("operator_name"), "status": "ERRO", "last_error": str(err)}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, antigo)
        if time.time() - t0 > 90:
            log(f"  {fid}: demorou {int(time.time() - t0)} s")


# Linhas acabadas a 14/09/2026 (área 4, aviso da Carris Metropolitana): a API ainda as lista, com um plano antigo prolongado até maio de 2027,
# mas o GTFS já não as tem. Ficavam na app sem horas. Se voltarem ao GTFS, entram outra vez (linhas no horário que a API não lista).
CM_LINHAS_ACABADAS = {"4416": "4417", "4418": "4417", "4425": "4426", "4440": "4481 e 4482", "4453": "4452"}


def process_carris_metropolitana(conn, have_prev):
    fid = "carris_metropolitana"
    try:
        t0 = time.time()
        _, lines_body = http_get(f"{CM_API}/lines", timeout=60)
        _, stops_body = http_get(f"{CM_API}/stops", timeout=120)
        ms = int((time.time() - t0) * 1000)
        lines = json.loads(lines_body)
        stops = json.loads(stops_body)
        if not lines or not stops:
            raise ValueError("a API devolveu listas vazias")
        log_fetch(conn, fid, f"{CM_API}/lines + /stops", 200, len(lines_body) + len(stops_body), ms,
                  f"{len(lines)} linhas e {len(stops)} paragens da API v2")
        delete_feed(conn, fid)
        insert_many(conn, "routes", (
            (f"cm:{ln.get('id')}", fid, ln.get("short_name") or str(ln.get("id")), ln.get("long_name") or "",
             3, ln.get("color") or "#FBC02D")
            for ln in lines if ln.get("id") is not None and str(ln.get("id")) not in CM_LINHAS_ACABADAS
        ))
        insert_many(conn, "stops", (
            (f"cm:{s.get('id')}", fid,
             s.get("long_name") or s.get("name") or s.get("tts_name") or f"Paragem {s.get('id')}",
             to_float(str(s.get("lat", ""))), to_float(str(s.get("lon", ""))),
             s.get("locality") or s.get("municipality_name") or "",
             f"cm:{s.get('parent_station')}" if s.get("parent_station") else None, 0)
            for s in stops if s.get("id") is not None
        ))
        row = {
            "id": fid, "operator_name": "Carris Metropolitana", "mode": "Autocarro", "feed_type": "api",
            "source_origin": "seed", "url": CM_API, "latest_url": CM_API, "auth_type": "none",
            "status": "OK", "progress": "OK", "lines_count": len(lines), "stops_count": len(stops),
            "trips_count": 0, "realtime_entities": "Veículos, Chegadas e Alertas (API v2 direta)",
            "last_ok": now_iso(), "last_fetch_at": now_iso(),
        }
        upsert_feed(conn, row)
        conn.commit()
        log(f"  OK  {fid}: {len(lines)} linhas, {len(stops)} paragens (API)")
        return row
    except Exception as err:  # noqa: BLE001
        log_fetch(conn, fid, CM_API, 0, 0, 0, "Falha", str(err))
        conn.commit()
        old = carry_over(conn, fid) if have_prev else None
        if old:
            old["last_error"] = f"Hoje falhou, mantidos os dados anteriores: {err}"
            upsert_feed(conn, old)
            conn.commit()
            return old
        row = {"id": fid, "operator_name": "Carris Metropolitana", "mode": "Autocarro", "feed_type": "api",
               "source_origin": "seed", "url": CM_API, "status": "ERROR", "progress": f"ERROR: {err}",
               "last_error": str(err), "last_fetch_at": now_iso()}
        upsert_feed(conn, row)
        conn.commit()
        return row


CM_GTFS = "https://api.carrismetropolitana.pt/gtfs"
CM_HORARIOS_DIAS = 8  # o GTFS da Carris Metropolitana é enorme, mas com 3 dias faltavam o sábado e o domingo seguintes (auditoria de 16/12/2026: horário vazio e planeador sem a CM a 20 e 21/12)


CM_PONTE_DIAS = PONTE_ANUAL_DIAS


def completar_cm(body, hoje):
    """Junta ao GTFS da Carris Metropolitana os dias em falta de uma área cujo plano acabou e ainda não tem o seguinte.
    A 24/12/2026 o ficheiro oficial já trazia os planos de 2027 das áreas 1, 3 e 4, mas a área 2 (Loures, Odivelas, Mafra
    e Vila Franca de Xira, 6 mil viagens por dia) acabava a 31/12: a partir de 1/1 o planeador ficava sem ela.
    Repete, até ao operador publicar o plano seguinte, o último dia normal igual (feriado: domingo; dia útil: o do mesmo dia da semana com
    mais viagens nas últimas 4 semanas, para não ficar preso ao horário das férias). Com o plano novo publicado, não faz nada."""
    with zipfile.ZipFile(io.BytesIO(body)) as zf:
        agencia = {r["route_id"]: r.get("agency_id") or "" for r in gtfs_rows(zf, "routes.txt")}
        viagens, dona = collections.Counter(), {}
        for r in gtfs_rows(zf, "trips.txt"):
            viagens[r["service_id"]] += 1
            dona[r["service_id"]] = agencia.get(r["route_id"], "")
        datas = list(gtfs_rows(zf, "calendar_dates.txt"))
        com_semanal = any(True for _ in gtfs_rows(zf, "calendar.txt"))
    if com_semanal or not datas:
        return body
    por = {}
    for r in datas:
        if r.get("exception_type") == "1" and r["service_id"] in dona:
            por.setdefault(dona[r["service_id"]], {}).setdefault(r["date"], set()).add(r["service_id"])
    ymd = lambda d: d.strftime("%Y%m%d")
    novas = []
    for ag, dias in sorted(por.items()):
        fim = datetime.datetime.strptime(max(dias), "%Y%m%d").date()
        if not (hoje - datetime.timedelta(days=CM_PONTE_DIAS) <= fim <= hoje + datetime.timedelta(days=CM_HORARIOS_DIAS + 3)):
            continue
        peso = lambda d: sum(viagens[x] for x in dias.get(ymd(d), ()))
        juntou = 0
        for i in range(max(1, (hoje - fim).days - 1), (hoje - fim).days + 22):
            d = fim + datetime.timedelta(days=i)
            fer = feriado_nacional(d)
            cand = [fim - datetime.timedelta(days=k) for k in range(28)]
            if fer or d.weekday() == 6:
                cand = [x for x in cand if x.weekday() == 6 and not feriado_nacional(x) and peso(x)]
                ref = cand[0] if cand else None
            else:
                cand = [x for x in cand if x.weekday() == d.weekday() and not feriado_nacional(x) and peso(x)]
                epoca = [] if d.weekday() == 5 else [x for x in (fim - datetime.timedelta(days=k) for k in range(PONTE_ANUAL_DIAS))
                                                     if x.weekday() == d.weekday() and mesma_epoca(d, x) and peso(x)][:4]
                ref = max(epoca or cand, key=peso) if epoca or cand else None
            if ref:
                novas += [(ymd(d), x) for x in sorted(dias[ymd(ref)])]
                juntou += 1
        if juntou:
            log(f"  cmh: a área {ag} acaba a {ymd(fim)} no ficheiro oficial; repeti o horário normal em {juntou} dias")
    if not novas:
        return body
    saida = io.BytesIO()
    with zipfile.ZipFile(io.BytesIO(body)) as zi, zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as zo:
        for nome in zi.namelist():
            if os.path.basename(nome).lower() != "calendar_dates.txt":
                zo.writestr(nome, zi.read(nome))
        txt = io.StringIO()
        w = csv.writer(txt, lineterminator="\n")
        w.writerow(["date", "exception_type", "service_id"])
        w.writerows([r["date"], r["exception_type"], r["service_id"]] for r in datas)
        w.writerows([d, "1", x] for d, x in novas)
        zo.writestr("calendar_dates.txt", txt.getvalue())
    return saida.getvalue()


def linhas_cm_em_falta(conn):
    """Linhas com viagens no GTFS que a API da Carris Metropolitana não lista: entram com os dados do GTFS.

    A 30/12/2026 faltavam a 4606 (Barreiro - Quinta Fonte da Prata, 72 viagens por dia), a 2527 e a 1705: apareciam sem número
    nos trajetos e não apareciam nas paragens. Corre antes de se apagarem as linhas «cmh»."""
    falta = conn.execute("""SELECT r.route_short_name, MAX(r.route_long_name), MAX(r.route_type), MAX(r.route_color) FROM routes r
        WHERE r.feed_id = 'cmh' AND COALESCE(r.route_short_name, '') != ''
          AND EXISTS (SELECT 1 FROM trips t WHERE t.feed_id = 'cmh' AND t.route_id = 'cmh:' || r.route_short_name)
          AND NOT EXISTS (SELECT 1 FROM routes a WHERE a.route_id = 'cm:' || r.route_short_name)
        GROUP BY r.route_short_name ORDER BY r.route_short_name""").fetchall()
    insert_many(conn, "routes", ((f"cm:{n}", "carris_metropolitana", n, longo or "", tipo if tipo is not None else 3, cor or "#FBC02D")
                                 for n, longo, tipo, cor in falta))
    return [r[0] for r in falta]


def process_horarios_cm(conn, today_dt):
    """Horários da Carris Metropolitana só para o planeador de viagens (feed "cmh").

    As paragens e linhas da Carris Metropolitana continuam a vir da API (feed carris_metropolitana,
    ids "cm:"), e as partidas que a app mostra também (tempo real). Aqui juntam-se as viagens do
    GTFS com outro prefixo ("cmh:"), sem paragens nem linhas próprias, para o planeador poder
    calcular percursos com a Carris Metropolitana sem duplicar nada no resto da app.
    """
    global WINDOW_DAYS
    fid = "cmh"
    t0 = time.time()
    try:
        original = None
        try:
            if SEM_FONTES:
                raise ValueError("ensaio sem fontes")
            _, body = http_get(CM_GTFS, timeout=300)
            with zipfile.ZipFile(io.BytesIO(body)) as zf:
                if not any(os.path.basename(n) == "stop_times.txt" for n in zf.namelist()):
                    raise ValueError("o ficheiro não tem stop_times.txt")
            original = body
        except Exception as err:  # noqa: BLE001
            copia = ler_ultima_copia(fid, today_dt.date())
            if not copia:
                raise
            body = copia[0]
            log(f"  AVISO cmh: GTFS da Carris Metropolitana falhou ({str(err)[:120]}); uso a cópia de {copia[2]}")
        log_fetch(conn, fid, CM_GTFS, 200, len(body), int((time.time() - t0) * 1000), "GTFS da Carris Metropolitana (planeador)")
        try:
            body = completar_cm(body, today_dt.date() if hasattr(today_dt, "date") else today_dt)
        except Exception as err:  # noqa: BLE001  (a ponte é um extra: nunca pode deixar a CM sem os horários que tem)
            log(f"  AVISO cmh: não deu para completar as datas ({str(err)[:150]})")
        delete_feed(conn, fid)
        guardado = WINDOW_DAYS
        WINDOW_DAYS = CM_HORARIOS_DIAS
        try:
            stats = ingest_gtfs(conn, fid, body, today_dt)
        finally:
            WINDOW_DAYS = guardado
        # As linhas passam a apontar para as da API ("1001" -> cmh:1001, o planeador lê cm:1001)
        conn.execute("""UPDATE trips SET route_id = 'cmh:' || COALESCE(
                          (SELECT r.route_short_name FROM routes r WHERE r.route_id = trips.route_id),
                          substr(trips.route_id, 5))
                        WHERE feed_id = ?""", (fid,))
        # Ligar cada paragem do GTFS à paragem da API: pelo mesmo código (com ou sem zeros à
        # esquerda) ou, se não houver, pela paragem da API mais perto (até 30 m).
        api = conn.execute("SELECT stop_id, stop_lat, stop_lon FROM stops WHERE feed_id = 'carris_metropolitana'").fetchall()
        por_codigo = {}
        grelha = {}
        for sid, la, lo in api:
            cod = sid[3:]
            por_codigo[cod] = sid
            por_codigo[cod.lstrip("0") or "0"] = sid
            if la is not None and lo is not None:
                grelha.setdefault((int(la * 500), int(lo * 400)), []).append((sid, la, lo))
        mapa = []
        for sid, la, lo in conn.execute("SELECT stop_id, stop_lat, stop_lon FROM stops WHERE feed_id = ?", (fid,)).fetchall():
            cod = sid[4:]
            alvo = por_codigo.get(cod) or por_codigo.get(cod.lstrip("0") or "0")
            if not alvo and la is not None and lo is not None:
                melhor, dmin = None, 30.0
                ci, cj = int(la * 500), int(lo * 400)
                for di in (-1, 0, 1):
                    for dj in (-1, 0, 1):
                        for asid, ala, alo in grelha.get((ci + di, cj + dj), []):
                            d = math.hypot((ala - la) * 111320, (alo - lo) * 111320 * math.cos(math.radians(la)))
                            if d < dmin:
                                melhor, dmin = asid, d
                alvo = melhor
            if alvo:
                mapa.append((sid, "cmh:" + alvo[3:]))
        total = conn.execute("SELECT COUNT(*) FROM stops WHERE feed_id = ?", (fid,)).fetchone()[0]
        iguais = len(mapa)
        conn.execute("CREATE TEMP TABLE IF NOT EXISTS mapa_cmh (de TEXT PRIMARY KEY, para TEXT)")
        conn.execute("DELETE FROM mapa_cmh")
        conn.executemany("INSERT OR REPLACE INTO mapa_cmh VALUES (?, ?)", mapa)
        conn.execute("""UPDATE stop_times SET stop_id = (SELECT para FROM mapa_cmh WHERE de = stop_times.stop_id)
                        WHERE feed_id = ? AND stop_id IN (SELECT de FROM mapa_cmh)""", (fid,))
        conn.execute("DROP TABLE mapa_cmh")
        conn.execute("DELETE FROM stops WHERE feed_id = ?", (fid,))
        novas = linhas_cm_em_falta(conn)
        if novas:
            log(f"  {fid}: linhas no horário que a API não lista, juntas à app: {', '.join(novas)}")
        conn.execute("DELETE FROM routes WHERE feed_id = ?", (fid,))
        taxa = (iguais or 0) / total if total else 0
        if taxa < 0.9 or not stats.get("stop_times"):
            delete_feed(conn, fid)
            conn.commit()
            log(f"  AVISO {fid}: paragens do GTFS não batem com a API ({iguais}/{total}); horários do planeador ignorados")
            return
        conn.commit()
        if original:
            guardar_ultima_copia(fid, original, CM_GTFS, today_dt.date())
        log(f"  OK  {fid}: {stats.get('trips')} viagens, {stats.get('stop_times')} horários (paragens iguais à API: {taxa:.0%})")
    except Exception as err:  # noqa: BLE001
        try:
            delete_feed(conn, fid)
            conn.commit()
        except Exception:  # noqa: BLE001
            pass
        log_fetch(conn, fid, CM_GTFS, 0, 0, 0, "Falha", str(err))
        conn.commit()
        log(f"  AVISO {fid}: sem horários da Carris Metropolitana para o planeador ({str(err)[:200]})")


UNIR_GTFS = "https://go.tmlmobilidade.pt/hub/api/v1/53JAZ/plans/gtfs"
# Cópia do último GTFS da UNIR que veio bem (cache privada do GitHub Actions, como a da STCP): se a plataforma da TML falhar
# num dia, o planeador continua com os horários da UNIR em vez de os perder.
UNIR_COPIA = os.path.join("fontes", "unir-horarios.zip")
UNIR_COPIA_MAX_DIAS = PONTE_ANUAL_DIAS


def _copia_unir(body=None):
    """Guarda (com body) ou lê a cópia do GTFS da UNIR. Lida: bytes, ou None se não houver ou tiver mais de 21 dias."""
    try:
        if body is not None:
            os.makedirs(os.path.dirname(UNIR_COPIA), exist_ok=True)
            with open(UNIR_COPIA + ".novo", "wb") as f:
                f.write(body)
            os.replace(UNIR_COPIA + ".novo", UNIR_COPIA)
            with open(os.path.join(os.path.dirname(UNIR_COPIA), ".unir-atualizada"), "w") as f:
                f.write(now_iso())
            return body
        if not os.path.exists(UNIR_COPIA):
            return None
        dia = datetime.datetime.fromtimestamp(os.path.getmtime(UNIR_COPIA), datetime.timezone.utc).date()
        if (datetime.datetime.now(datetime.timezone.utc).date() - dia).days > UNIR_COPIA_MAX_DIAS:
            log(f"  unirh: cópia de {dia} é antiga demais; não se usa")
            return None
        with open(UNIR_COPIA, "rb") as f:
            dados = f.read()
        return dados if dados[:2] == b"PK" else None
    except OSError as err:
        log(f"  unirh: cópia ({err})")
        return None


UNIR_PLANOS = "https://go.tmlmobilidade.pt/hub/api/v1/53JAZ/plans"
# colunas com identificadores que podem repetir-se entre ficheiros de operadores diferentes
_UNIR_IDS = ("trip_id", "service_id", "shape_id", "route_id", "stop_id", "parent_station", "pattern_id", "agency_id", "block_id")


def juntar_gtfs(principal, extra, prefixo):
    """Junta ao GTFS principal (bytes de um zip) outro GTFS, com os identificadores do segundo prefixados para não
    colidirem. Os stops do extra guardam o stop_code (a ligação às paragens da UNIR faz-se por ele)."""
    tabelas = {}
    for corpo, pre in ((principal, ""), (extra, prefixo)):
        with zipfile.ZipFile(io.BytesIO(corpo)) as zf:
            for nome in zf.namelist():
                base_n = os.path.basename(nome).lower()
                if not base_n.endswith(".txt") or (pre and base_n == "feed_info.txt"):
                    continue
                linhas = list(gtfs_rows(zf, base_n))
                if pre:
                    for r in linhas:
                        for c in _UNIR_IDS:
                            if r.get(c):
                                r[c] = pre + r[c]
                cab, todas = tabelas.setdefault(base_n, ([], []))
                for r in linhas:
                    for c in r:
                        if c not in cab:
                            cab.append(c)
                todas.extend(linhas)
    saida = io.BytesIO()
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_DEFLATED) as zo:
        for base_n, (cab, todas) in tabelas.items():
            txt = io.StringIO()
            w = csv.DictWriter(txt, fieldnames=cab, extrasaction="ignore", lineterminator="\n")
            w.writeheader()
            w.writerows(todas)
            zo.writestr(base_n, txt.getvalue())
    return saida.getvalue()


def planos_unir_em_falta(body, planos, hoje):
    """Planos ativos da UNIR (lista da plataforma GO) cujo operador não vem no GTFS juntado. A 13/12/2026 o ficheiro
    juntado trazia só UT1, UT2, UT4 e UT5: faltava a UT3 (Póvoa de Varzim e Vila do Conde, 43 linhas, ex.: 3535)."""
    with zipfile.ZipFile(io.BytesIO(body)) as zf:
        tem = {(r.get("agency_code") or "").strip() for r in gtfs_rows(zf, "agency.txt")}
    dia = int(hoje.strftime("%Y%m%d"))
    faltam = {}
    for p in planos:
        cod = p.get("agency_code") or ""
        url = p.get("operation_gtfs_normalized_url") or ""
        if not cod or cod in tem or not url:
            continue
        if int(p.get("active_from") or 0) > dia:
            continue
        # O plano que está a valer; sem ele, o último que valeu, até ano e pouco depois de acabar: os planos acabam todos a
        # 31/12 e um plano novo publicado tarde tirava da app as 43 linhas da Póvoa e de Vila do Conde
        limite = int((hoje - datetime.timedelta(days=PONTE_ANUAL_DIAS)).strftime("%Y%m%d"))
        if int(p.get("active_until") or 0) < limite:
            continue
        chave = lambda x: (int(x.get("active_until") or 0) >= dia, int(x.get("active_from") or 0))
        if cod not in faltam or chave(p) > chave(faltam[cod]):
            faltam[cod] = p
    return [faltam[c] for c in sorted(faltam)]


FIM_DO_PLANO_UNIR = {}  # {operador: último dia do plano} dos planos juntados à parte


def completar_unir(body, hoje):
    """Junta ao GTFS da UNIR os operadores que faltam, cada um pelo seu plano ativo na plataforma GO."""
    FIM_DO_PLANO_UNIR.clear()
    try:
        _, txt = http_get(UNIR_PLANOS, timeout=60)
        planos = json.loads(txt).get("data") or []
    except Exception as err:  # noqa: BLE001
        log(f"  unirh: lista de planos falhou ({str(err)[:120]}); só o ficheiro juntado")
        return body
    for p in planos_unir_em_falta(body, planos, hoje):
        try:
            _, extra = http_get(p["operation_gtfs_normalized_url"], timeout=300)
            extra = unwrap_zip(extra)
            # como no tempo real: «[plano][operador]viagem». Só com o plano, o autocarro via-se no mapa mas nunca batia com o
            # horário (611 das 4586 viagens da UNIR a 21/12/2026)
            body = juntar_gtfs(body, extra, f"[{p.get('_id') or p['agency_code']}]" + (f"[{p['agency_id']}]" if p.get("agency_id") else ""))
            FIM_DO_PLANO_UNIR[p.get("agency_id") or p["agency_code"]] = str(p.get("active_until") or "")
            log(f"  unirh: juntei {p['agency_code']} ({p.get('agency_name') or ''}), plano {p.get('_id')}")
        except Exception as err:  # noqa: BLE001
            log(f"  AVISO unirh: {p.get('agency_code')} em falta e o plano dele falhou ({str(err)[:120]})")
    return body


def process_horarios_unir(conn, today_dt):
    """Horários da UNIR só para o planeador de viagens (feed "unirh"), do GTFS que a TMP publica na plataforma GO da TML.

    Como o "cmh" da Carris Metropolitana: as paragens e as linhas continuam a ser as da AMP (feed "unir", "unir:<código>"),
    e as partidas que a app mostra também. Aqui juntam-se só as viagens, com as linhas "unirh:<número>" e as paragens
    escritas "unirh:<código da UNIR>" (o planeador lê "unir:<código>"). A ligação às paragens da UNIR faz-se pelo código
    antigo da AMP (legacy_ids, "KJTOU-prg:aro:446" -> "aro:446") ou, sem ele, pela paragem da UNIR mais perto (até 30 m).
    Os códigos das viagens ficam os da TMP: são os que o tempo real da TMP usa.
    """
    global WINDOW_DAYS
    fid = "unirh"
    t0 = time.time()
    body = None
    try:
        if SEM_FONTES:
            raise ValueError("ensaio sem fontes")
        _, body = http_get(UNIR_GTFS, timeout=300)
        body = unwrap_zip(body)
        with zipfile.ZipFile(io.BytesIO(body)) as zf:
            if "stop_times.txt" not in {os.path.basename(n).lower() for n in zf.namelist()}:
                raise ValueError("o ficheiro não tem stop_times.txt")
        body = completar_unir(body, today_dt)
        body = unir_nap.escolher(body, today_dt, juntar_gtfs, log, fim_do_plano=FIM_DO_PLANO_UNIR)  # lotes sem plano em vigor na TML: o horário oficial do NAP
        log_fetch(conn, fid, UNIR_GTFS, 200, len(body), int((time.time() - t0) * 1000), "GTFS da UNIR (planeador)")
        _copia_unir(body)
    except Exception as err:  # noqa: BLE001
        body = _copia_unir()
        try:
            body = unir_nap.escolher(body, today_dt, juntar_gtfs, log)
        except Exception as err2:  # noqa: BLE001
            log(f"  unirh: horário do NAP por ler ({str(err2)[:120]})")
        log_fetch(conn, fid, UNIR_GTFS, 0, 0, int((time.time() - t0) * 1000), "Falha" + (" (a usar a cópia)" if body else ""), str(err))
        log(f"  AVISO {fid}: GTFS da UNIR falhou ({str(err)[:160]})" + ("; a usar a cópia" if body else "; sem horários da UNIR no planeador"))
        if not body:
            conn.commit()
            return
    try:
        delete_feed(conn, fid)
        stats = ingest_gtfs(conn, fid, body, today_dt, ponte_dias=PONTE_ANUAL_DIAS)
        conn.execute("""UPDATE trips SET route_id = 'unirh:' || COALESCE(
                          (SELECT r.route_short_name FROM routes r WHERE r.route_id = trips.route_id), substr(trips.route_id, 7))
                        WHERE feed_id = ?""", (fid,))
        # Paragens da UNIR (as da AMP) por código e por proximidade
        unir = conn.execute("SELECT stop_id, stop_lat, stop_lon FROM stops WHERE feed_id = 'unir'").fetchall()
        codigos = {sid[5:] for sid, _, _ in unir}
        grelha = {}
        for sid, la, lo in unir:
            if la is not None and lo is not None:
                grelha.setdefault((int(la * 500), int(lo * 400)), []).append((sid, la, lo))
        with zipfile.ZipFile(io.BytesIO(body)) as zf:
            originais = list(gtfs_rows(zf, "stops.txt"))
        mapa = []
        for r in originais:
            sid = r.get("stop_id")
            if not sid:
                continue
            alvo = None
            for x in (r.get("legacy_ids") or "").split("|"):
                cod = x.split("-", 1)[1] if "-" in x else x
                cod = cod[4:] if cod.startswith("prg:") else cod
                if cod in codigos:
                    alvo = cod
                    break
            if not alvo:
                # ficheiros de um só operador (ex.: UT3) não trazem legacy_ids: o código vem no stop_code ("pov:140")
                for cod in (r.get("stop_code") or "", re.sub(r"^(\[[^\]]*\])+", "", sid)):
                    cod = cod[4:] if cod.startswith("prg:") else cod
                    if cod in codigos:
                        alvo = cod
                        break
            if not alvo:
                try:
                    la, lo = float(r.get("stop_lat")), float(r.get("stop_lon"))
                except (TypeError, ValueError):
                    la = lo = None
                if la is not None:
                    melhor, dmin = None, 30.0
                    ci, cj = int(la * 500), int(lo * 400)
                    for di in (-1, 0, 1):
                        for dj in (-1, 0, 1):
                            for usid, ula, ulo in grelha.get((ci + di, cj + dj), []):
                                d = math.hypot((ula - la) * 111320, (ulo - lo) * 111320 * math.cos(math.radians(la)))
                                if d < dmin:
                                    melhor, dmin = usid, d
                    alvo = melhor[5:] if melhor else None
            if alvo:
                mapa.append((f"{fid}:{sid}", f"{fid}:{alvo}"))
        total = len(originais)
        conn.execute("CREATE TEMP TABLE IF NOT EXISTS mapa_unirh (de TEXT PRIMARY KEY, para TEXT)")
        conn.execute("DELETE FROM mapa_unirh")
        conn.executemany("INSERT OR REPLACE INTO mapa_unirh VALUES (?, ?)", mapa)
        conn.execute("""UPDATE stop_times SET stop_id = (SELECT para FROM mapa_unirh WHERE de = stop_times.stop_id)
                        WHERE feed_id = ? AND stop_id IN (SELECT de FROM mapa_unirh)""", (fid,))
        conn.execute("DROP TABLE mapa_unirh")
        conn.execute("DELETE FROM stops WHERE feed_id = ?", (fid,))
        conn.execute("DELETE FROM routes WHERE feed_id = ?", (fid,))
        taxa = len(mapa) / total if total else 0
        if taxa < 0.9 or not stats.get("stop_times"):
            delete_feed(conn, fid)
            conn.commit()
            log(f"  AVISO {fid}: paragens do GTFS não batem com as da UNIR ({len(mapa)}/{total}); horários da UNIR ignorados")
            return
        conn.commit()
        log(f"  OK  {fid}: {stats.get('trips')} viagens, {stats.get('stop_times')} horários (paragens iguais às da UNIR: {taxa:.0%})")
    except Exception as err:  # noqa: BLE001
        try:
            delete_feed(conn, fid)
            conn.commit()
        except Exception:  # noqa: BLE001
            pass
        log(f"  AVISO {fid}: sem horários da UNIR para o planeador ({str(err)[:200]})")


UNIR_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "unir")
UNIR_COR = "#CE9926"  # amarelo-torrado dos autocarros UNIR


def process_unir(conn):
    """Rede UNIR (Área Metropolitana do Porto): paragens e linhas da AMP.

    Os servidores da AMP só respondem a ligações de Portugal, por isso os dados vêm de ficheiros
    deste repositório (unir/), obtidos a partir de um telemóvel em Portugal. Os horários não ficam
    na base: a app pede as partidas à AMP diretamente do telemóvel de quem a usa.
    """
    fid = "unir"
    base = {"id": fid, "operator_name": "UNIR", "mode": "Autocarro", "feed_type": "amp",
            "source_origin": "seed", "url": "https://paragens.amp.pt/", "auth_type": "none",
            "license_url": "https://www.unirmobilidade.pt/"}
    try:
        with open(os.path.join(UNIR_DIR, "paragens.json"), encoding="utf-8") as fh:
            dados = json.load(fh)
        paragens = dados.get("paragens") or []
        if len(paragens) < 1000:
            raise ValueError(f"só {len(paragens)} paragens no ficheiro")
        nomes = {}
        caminho_linhas = os.path.join(UNIR_DIR, "linhas.json")
        if os.path.exists(caminho_linhas):
            with open(caminho_linhas, encoding="utf-8") as fh:
                nomes = {str(k): v for k, v in (json.load(fh).get("linhas") or {}).items()}
        sequencias = {}
        caminho_seq = os.path.join(UNIR_DIR, "sequencias.json")
        if os.path.exists(caminho_seq):
            with open(caminho_seq, encoding="utf-8") as fh:
                for chave, lista in (json.load(fh).get("sequencias") or {}).items():
                    for i, cod in enumerate(lista):
                        sequencias[(chave, cod)] = i + 1
        delete_feed(conn, fid)
        conn.execute("DELETE FROM stop_routes WHERE feed_id = ?", (fid,))
        linhas = set()
        ligacoes = []
        for p in paragens:
            cod = str(p.get("c") or "").strip()
            if not cod:
                continue
            for linha, sentido in p.get("l") or []:
                linha = str(linha).strip()
                if not linha:
                    continue
                linhas.add(linha)
                ligacoes.append((fid, f"unir:{cod}", f"unir:{linha}", int(sentido or 0),
                                 sequencias.get((f"{linha}_{int(sentido or 0)}", cod))))
        insert_many(conn, "stops", (
            (f"unir:{p['c']}", fid, " ".join(str(p.get("n") or p.get("a") or f"Paragem {p['c']}").split()),
             float(p["la"]), float(p["lo"]), p.get("m") or "", None, 0)
            for p in paragens if p.get("c")
        ))
        insert_many(conn, "routes", (
            (f"unir:{l}", fid, l, (nomes.get(l) or {}).get("nome") or "", int((nomes.get(l) or {}).get("tipo") or 3),
             (nomes.get(l) or {}).get("cor") or UNIR_COR)
            for l in sorted(linhas)
        ))
        conn.executemany("INSERT OR REPLACE INTO stop_routes (feed_id, stop_id, route_id, direction_id, stop_sequence)"
                         " VALUES (?, ?, ?, ?, ?)", ligacoes)
        meta = dados.get("meta") or {}
        log_fetch(conn, fid, "unir/paragens.json", 200, 0, 0,
                  f"{len(linhas)} linhas e {len(paragens)} paragens (AMP, obtido em {meta.get('obtido', '?')})")
        row = dict(base)
        row.update({"status": "OK", "progress": "OK", "lines_count": len(linhas), "stops_count": len(paragens),
                    "trips_count": 0, "realtime_entities": "Partidas da AMP (pedidas pelo telemóvel)",
                    "valid_from": meta.get("obtido"), "last_ok": now_iso(), "last_fetch_at": now_iso()})
        upsert_feed(conn, row)
        conn.commit()
        log(f"  OK  {fid}: {len(linhas)} linhas, {len(paragens)} paragens (ficheiro da AMP de {meta.get('obtido', '?')})")
        return row
    except Exception as err:  # noqa: BLE001
        log(f"  ERRO {fid}: {err}")
        row = dict(base)
        row.update({"status": "ERROR", "progress": f"ERROR: {err}", "last_error": str(err), "last_fetch_at": now_iso()})
        upsert_feed(conn, row)
        conn.commit()
        return row


DIAS_COLUNA = ["monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"]


URL_DESENHOS_EXTRA = os.environ.get(
    "PAROU_DESENHOS_URL", "https://github.com/solobxy/parou-dados/releases/download/desenhos/desenhos-extra.json.gz")


def descarregar_gz_json(url, tentativas=4, espera_s=20):
    """JSON comprimido de uma release, com várias tentativas: quando o workflow que o faz o está a substituir
    (upload --clobber), o ficheiro desaparece uns segundos e a base saía sem ele (aconteceu a 8/11/2026 com os desenhos)."""
    ultimo = None
    for i in range(tentativas):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "parou-dados"})
            with urllib.request.urlopen(req, timeout=120) as r:
                return json.loads(gzip.decompress(r.read()).decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            ultimo = e
            if i < tentativas - 1:
                time.sleep(espera_s)
    raise ultimo


def carregar_desenhos_extra():
    """Desenhos pela estrada das linhas que não os trazem (UNIR, CP, metros), feitos à parte pelo workflow «Estradas»
    (auditoria/estradas.py). Se não existirem ou não se conseguirem ler, a base sai sem eles: nada falha."""
    try:
        dados = descarregar_gz_json(URL_DESENHOS_EXTRA)
        if isinstance(dados, dict) and isinstance(dados.get("caminhos"), dict):
            log(f"Desenhos extra: {len(dados['caminhos'])} sequências ({dados.get('criado', '?')})")
            return dados
    except Exception as e:  # noqa: BLE001
        log(f"Sem desenhos extra ({str(e)[:100]}): a base sai só com os desenhos dos horários")
    return None


def aplicar_desenhos_extra(conn, extras):
    """Liga os desenhos extra às linhas, pela chave da sequência de paragens (chave_padrao):
    - UNIR: um desenho por linha e sentido (tabela route_shapes);
    - operadores desenhados pelo carril (extras["carris"], ex.: CP, Metro): cada viagem com essa sequência de paragens passa a usar o desenho.
    Devolve quantos desenhos ficaram ligados, por grupo."""
    caminhos = (extras or {}).get("caminhos") or {}
    contagem = {"unir": 0, "viagens": 0, "autocarros": 0}
    if not caminhos:
        return contagem
    novos = set()

    def guardar(chave, feed):
        sid = "osrm:" + chave
        if sid not in novos:
            conn.execute("INSERT OR REPLACE INTO shapes (shape_id, feed_id, pontos) VALUES (?, ?, ?)", (sid, feed, caminhos[chave]))
            novos.add(sid)
        return sid

    # UNIR: sequências de paragens por linha e sentido
    seqs = {}
    for rota, sentido, sid in conn.execute(
            "SELECT route_id, direction_id, stop_id FROM stop_routes WHERE route_id LIKE 'unir:%' AND stop_sequence IS NOT NULL "
            "ORDER BY route_id, direction_id, stop_sequence"):
        seqs.setdefault((rota, sentido), []).append(sid)
    for (rota, sentido), ids in seqs.items():
        chave = chave_padrao(ids)
        if chave in caminhos:
            conn.execute("INSERT OR REPLACE INTO route_shapes (route_id, direction_id, shape_id) VALUES (?, ?, ?)",
                         (rota, sentido, guardar(chave, "unir")))
            contagem["unir"] += 1

    # Operadores desenhados pelo carril: viagem a viagem, pela sequência das suas paragens
    for feed in extras.get("carris") or []:
        atual, ids, ligacoes = None, [], []

        def fecha():
            if atual is not None and len(ids) >= 2:
                chave = chave_padrao(ids)
                if chave in caminhos:
                    ligacoes.append((guardar(chave, feed), atual))
        for tid, sid in conn.execute(
                "SELECT t.trip_id, st.stop_id FROM trips t JOIN stop_times st ON st.trip_id = t.trip_id "
                "WHERE t.feed_id = ? ORDER BY t.trip_id, st.stop_sequence", (feed,)):
            if tid != atual:
                fecha()
                atual, ids = tid, []
            ids.append(sid)
        fecha()
        conn.executemany("UPDATE trips SET shape_id = ? WHERE trip_id = ?", ligacoes)
        contagem["viagens"] += len(ligacoes)

    # Autocarros sem desenho, ou com um desenho oficial que não serve à viagem (lista do estradas.py): só essas viagens
    # ganham o desenho pelas estradas; as que têm um desenho oficial bom ficam com ele
    maus = set((extras or {}).get("desenhos_maus") or [])
    contagem["autocarros"] = 0
    for feed in extras.get("autocarros") or []:
        atual, forma, ids, ligacoes = None, None, [], []

        def fecha_a():
            if atual is not None and len(ids) >= 2 and (forma is None or forma in maus):
                chave = chave_padrao(ids)
                if chave in caminhos:
                    ligacoes.append((guardar(chave, feed), atual))
        for tid, sh, sid in conn.execute(
                "SELECT t.trip_id, t.shape_id, st.stop_id FROM trips t JOIN stop_times st ON st.trip_id = t.trip_id "
                "WHERE t.feed_id = ? ORDER BY t.trip_id, st.stop_sequence", (feed,)):
            if tid != atual:
                fecha_a()
                atual, forma, ids = tid, sh, []
            ids.append(sid)
        fecha_a()
        conn.executemany("UPDATE trips SET shape_id = ? WHERE trip_id = ?", ligacoes)
        contagem["autocarros"] += len(ligacoes)

    # Desenhos que deixaram de ser usados (por exemplo, os esparsos do metro que o do mapa de carris substituiu)
    conn.execute("DELETE FROM shapes WHERE shape_id NOT IN (SELECT shape_id FROM trips WHERE shape_id IS NOT NULL) "
                 "AND shape_id NOT IN (SELECT shape_id FROM route_shapes)")
    conn.commit()
    return contagem


URL_CAMINHOS = os.environ.get(
    "PAROU_URL_CAMINHOS", "https://github.com/solobxy/parou-dados/releases/download/caminhos/caminhos.sqlite.gz")


def juntar_caminhos_a_pe(conn, url=None, tentativas=4, espera_s=20):
    """Rede de caminhos a pé (ruas, passeios, escadas) em mosaicos, feita pelo workflow «Caminhos a pé»
    (caminhos_a_pe.py): a app usa-a para desenhar os troços a pé pelas ruas. Sem ela (ou estragada) a base sai sem a
    tabela e a app desenha em linha reta, como antes. Devolve quantos mosaicos ficaram."""
    url = url or URL_CAMINHOS
    tmp = None
    try:
        dados = None
        for i in range(tentativas):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "parou-dados"})
                with urllib.request.urlopen(req, timeout=300) as r:
                    dados = gzip.decompress(r.read())
                break
            except Exception:  # noqa: BLE001
                if i == tentativas - 1:
                    raise
                time.sleep(espera_s)
        tmp = os.path.join(os.path.dirname(os.path.abspath(__file__)), f".caminhos-{os.getpid()}.sqlite")
        with open(tmp, "wb") as f:
            f.write(dados)
        conn.execute("ATTACH DATABASE ? AS fonte_ape", (tmp,))
        try:
            # "main." sempre: sem isso o DROP apagava a tabela da base anexada (mesmo nome) quando a principal não a tem
            conn.execute("DROP TABLE IF EXISTS main.ape")
            conn.execute("CREATE TABLE main.ape (t INTEGER PRIMARY KEY, d BLOB NOT NULL)")
            conn.execute("INSERT INTO main.ape (t, d) SELECT t, d FROM fonte_ape.ape")
            conn.commit()
        finally:
            conn.execute("DETACH DATABASE fonte_ape")
        n = conn.execute("SELECT COUNT(*) FROM main.ape").fetchone()[0]
        if conn.execute("SELECT 1 FROM sqlite_master WHERE name = 'app_state'").fetchone():
            conn.execute("INSERT OR REPLACE INTO app_state (key, value) VALUES ('caminhos_a_pe', ?)", (str(n),))
            conn.commit()
        return n
    except Exception as e:  # noqa: BLE001
        log(f"Sem caminhos a pé ({str(e)[:100]}): a app desenha os troços a pé em linha reta")
        try:
            conn.rollback()
            conn.execute("DROP TABLE IF EXISTS main.ape")
        except sqlite3.Error:
            pass
        return 0
    finally:
        if tmp and os.path.exists(tmp):
            os.remove(tmp)


URL_LOCAIS = os.environ.get(
    "PAROU_LOCAIS_URL", "https://github.com/solobxy/parou-dados/releases/download/locais/locais.json.gz")


def carregar_locais():
    """Locais de Portugal (OpenStreetMap) para a pesquisa «Para onde vais?», feitos à parte pelo workflow «Locais»
    (locais.py). Se não existirem ou não se conseguirem ler, a base sai sem eles: a app usa só as paragens."""
    try:
        dados = descarregar_gz_json(URL_LOCAIS)
        if isinstance(dados, dict) and isinstance(dados.get("linhas"), list) and len(dados["linhas"]) > 1000:
            log(f"Locais: {len(dados['linhas'])} ({dados.get('criado', '?')})")
            return dados
        log("Locais: lista vazia ou curta demais, fica sem eles")
    except Exception as e:  # noqa: BLE001
        log(f"Sem locais ({str(e)[:100]}): a pesquisa de destinos fica só com as paragens")
    return None


# Locais que o OpenStreetMap não tem com o nome por que são procurados: [nome, categoria, sítio, lat, lon, importância, outros nomes].
# A posição é a da morada oficial (30/12/2026: esmae.ipp.pt, Rua da Alegria 503, 4000-045 Porto).
LOCAIS_A_MAO = [
    ["Escola Superior de Música e Artes do Espetáculo", "universidade", "Porto", 41.153834, -8.604226, 0.7, "ESMAE|Teatro Helena Sá e Costa"],
]


def celula_locais(lat, lon):
    """Palavra da zona (~10 km) de um local, para a pesquisa perto de quem procura (a app usa a mesma conta)"""
    return f"zq{int(math.floor(lat * 10))}y{int(math.floor(-lon * 10))}"


def gravar_locais(conn, dados):
    """Tabela locais (pela ordem de importância: o rowid é a posição) e o índice de texto locais_fts (FTS5, sem acentos).
    Cada local entra no índice com os nomes e a palavra da sua zona (zq…), para se procurar só perto de alguém."""
    conn.execute("DROP TABLE IF EXISTS locais")
    conn.execute("DROP TABLE IF EXISTS locais_fts")
    conn.execute("CREATE TABLE locais (id INTEGER PRIMARY KEY, nome TEXT NOT NULL, cat TEXT NOT NULL, sitio TEXT, "
                 "lat REAL NOT NULL, lon REAL NOT NULL, imp REAL NOT NULL, alt TEXT)")
    conn.execute("CREATE VIRTUAL TABLE locais_fts USING fts5(texto, content='', columnsize=0, detail='none', "
                 "tokenize='unicode61 remove_diacritics 2')")
    linhas = []
    fts = []
    tem = {str(l[0]).lower() for l in dados["linhas"] if l and l[0]}
    a_mao = [l for l in LOCAIS_A_MAO if l[0].lower() not in tem]
    for i, l in enumerate(dados["linhas"][:2000] + a_mao + dados["linhas"][2000:], 1):
        nome, cat, sitio, lat, lon, imp, alt = (l + [None] * 7)[:7]
        if not nome or lat is None or lon is None:
            continue
        linhas.append((i, nome, cat, sitio or "", float(lat), float(lon), float(imp or 0), alt or ""))
        fts.append((i, f"{nome} {(alt or '').replace('|', ' ')} {celula_locais(float(lat), float(lon))}"))
    conn.executemany("INSERT INTO locais VALUES (?, ?, ?, ?, ?, ?, ?, ?)", linhas)
    conn.executemany("INSERT INTO locais_fts (rowid, texto) VALUES (?, ?)", fts)
    conn.execute("INSERT INTO locais_fts (locais_fts) VALUES ('optimize')")
    conn.execute("INSERT OR REPLACE INTO app_state (key, value) VALUES (?, ?)",
                 ("locais_versao", json.dumps({"criado": dados.get("criado"), "n": len(linhas)})))
    conn.commit()
    return len(linhas)


def completar_destinos(conn):
    """Viagens sem destino (alguns operadores, como a Carris, não preenchem o trip_headsign): usa o nome da última
    paragem da viagem, que é o sítio para onde ela realmente vai. Percursos circulares (acabam onde começam) ficam
    como estão: a app mostra então o nome da linha."""
    ultima = """(SELECT s.stop_name FROM stop_times st
                 JOIN stops s ON s.stop_id = CASE WHEN st.stop_id LIKE 'cmh:%' THEN 'cm:' || substr(st.stop_id, 5) ELSE st.stop_id END
                 WHERE st.trip_id = trips.trip_id ORDER BY st.stop_sequence {} LIMIT 1)"""
    fim, inicio = ultima.format("DESC"), ultima.format("ASC")
    n = conn.execute(f"""UPDATE trips SET trip_headsign = {fim}
        WHERE (trip_headsign IS NULL OR TRIM(trip_headsign) = '')
          AND {fim} IS NOT NULL AND {fim} <> COALESCE({inicio}, '')""").rowcount
    # Nomes de paragens com o código no fim (Madeira: «Aeroporto (68209)», «Marina (CF00001)»): o código serve para
    # distinguir paragens, não destinos. Só códigos com 3 ou mais algarismos («Linha (2)» fica).
    codigo = re.compile(r"\s*\((?:CF)?\d{3,}[A-Z]{0,2}\)\s*$")
    limpos = [(codigo.sub("", h), rid) for rid, h in conn.execute(
        "SELECT rowid, trip_headsign FROM trips WHERE trip_headsign LIKE '%)'") if codigo.search(h) and codigo.sub("", h)]
    conn.executemany("UPDATE trips SET trip_headsign = ? WHERE rowid = ?", limpos)
    conn.commit()
    log(f"Destinos completados com a última paragem: {n} viagens (sem código da paragem: {len(limpos)})")
    trocar_destinos_iguais_a_partida(conn)


def trocar_destinos_iguais_a_partida(conn):
    """Viagens com o destino igual à primeira paragem que acabam noutro sítio: o letreiro ficou o do sentido contrário (30/12/2026:
    a 1997 Caxias → Cascais dizia «Caxias (Estação)»). Passa a ser a última paragem. As circulares (acabam a menos de 500 m de onde
    começam, ou com o mesmo nome) ficam como estão."""
    def limpo(t):
        t = "".join(c for c in unicodedata.normalize("NFD", str(t or "").lower()) if unicodedata.category(c) != "Mn")
        return " ".join(re.sub(r"[^a-z0-9 ]", " ", t).split())
    paragem = """(SELECT CASE WHEN st.stop_id LIKE 'cmh:%' THEN 'cm:' || substr(st.stop_id, 5) WHEN st.stop_id LIKE 'unirh:%' THEN 'unir:' || substr(st.stop_id, 7)
                 ELSE st.stop_id END FROM stop_times st WHERE st.trip_id = t.trip_id ORDER BY st.stop_sequence {} LIMIT 1)"""
    onde = {r[0]: (r[1], r[2], r[3]) for r in conn.execute("SELECT stop_id, stop_name, stop_lat, stop_lon FROM stops")}
    trocas, exemplos = [], []
    for tid, destino, a, z in conn.execute(
            f"SELECT t.trip_id, t.trip_headsign, {paragem.format('ASC')}, {paragem.format('DESC')} FROM trips t WHERE t.trip_headsign <> ''"):
        ini, fim = onde.get(a), onde.get(z)
        if not ini or not fim or limpo(destino) != limpo(ini[0]):
            continue
        nf = limpo(fim[0])
        if not nf or sorted(nf.split()) == sorted(limpo(destino).split()) or set(limpo(destino).split()) <= set(nf.split()):
            continue
        if None in (ini[1], ini[2], fim[1], fim[2]) or math.hypot((ini[1] - fim[1]) * 111_000, (ini[2] - fim[2]) * 85_000) < 500:
            continue
        trocas.append((fim[0], tid))
        if len(exemplos) < 5:
            exemplos.append(f"{destino} → {fim[0]}")
    conn.executemany("UPDATE trips SET trip_headsign = ? WHERE trip_id = ?", trocas)
    conn.commit()
    if trocas:
        log(f"Destinos iguais à partida, trocados pela última paragem: {len(trocas)} viagens ({'; '.join(dict.fromkeys(exemplos))})")
    return len(trocas)


def viagens_ativas(conn, dia):
    """Viagens por operador ativas num dia, com EXATAMENTE a mesma regra que a app usa."""
    ymd, col = dia.strftime("%Y%m%d"), DIAS_COLUNA[dia.weekday()]
    sql = f"""
        SELECT t.feed_id, COUNT(*) FROM trips t
        WHERE ((t.feed_id, t.service_id) IN (
            SELECT feed_id, service_id FROM calendar WHERE start_date <= '{ymd}' AND end_date >= '{ymd}' AND {col} = 1
            UNION SELECT feed_id, service_id FROM calendar_dates WHERE date = '{ymd}' AND exception_type = 1
            EXCEPT SELECT feed_id, service_id FROM calendar_dates WHERE date = '{ymd}' AND exception_type = 2)
          OR t.feed_id NOT IN (SELECT feed_id FROM calendar UNION SELECT feed_id FROM calendar_dates))
        GROUP BY t.feed_id"""
    return {fid: n for fid, n in conn.execute(sql)}


def viagens_por_servico(conn, feed_id, dia):
    ymd, col = dia.strftime("%Y%m%d"), DIAS_COLUNA[dia.weekday()]
    return conn.execute(f"""SELECT service_id, COUNT(*) FROM trips WHERE feed_id = ? AND service_id IN (
            SELECT service_id FROM calendar WHERE feed_id = ? AND start_date <= '{ymd}' AND end_date >= '{ymd}' AND {col} = 1
            UNION SELECT service_id FROM calendar_dates WHERE feed_id = ? AND date = '{ymd}' AND exception_type = 1
            EXCEPT SELECT service_id FROM calendar_dates WHERE feed_id = ? AND date = '{ymd}' AND exception_type = 2)
        GROUP BY service_id""", (feed_id,) * 4).fetchall()


def viagens_repetidas(conn, dia, minimo=20, parte=0.02):
    """{feed: [repetidas, total]} dos operadores com muitas viagens iguais nesse dia (mesma linha, mesma partida e mesma chegada): quase
    sempre é o mesmo horário a entrar de duas fontes (a 2/1/2027 a UT3 da UNIR, 775 viagens). Umas poucas há sempre: são dois autocarros."""
    fora = {}
    for (fid,) in conn.execute("SELECT DISTINCT feed_id FROM trips").fetchall():
        servicos = [r[0] for r in viagens_por_servico(conn, fid, dia)]
        if not servicos:
            continue
        conn.execute("CREATE TEMP TABLE IF NOT EXISTS servicos_do_dia (s TEXT PRIMARY KEY)")
        conn.execute("DELETE FROM servicos_do_dia")
        conn.executemany("INSERT OR IGNORE INTO servicos_do_dia VALUES (?)", ((x,) for x in servicos))
        total, unicas = conn.execute("""SELECT COUNT(*), COUNT(DISTINCT k) FROM (
            SELECT t.route_id || '|' || MIN(printf('%06d', s.departure_secs) || s.stop_id) || '|' || MAX(printf('%06d', s.arrival_secs) || s.stop_id) k
            FROM trips t JOIN servicos_do_dia d ON d.s = t.service_id JOIN stop_times s ON s.trip_id = t.trip_id
            WHERE t.feed_id = ? GROUP BY t.trip_id)""", (fid,)).fetchone()
        if total - unicas >= minimo and total - unicas > total * parte:
            fora[fid] = [total - unicas, total]
    return fora


def verificar_saude(conn, today_dt):
    """Verificação diária escrita no manifest: viagens ativas hoje/amanhã e o calendário do Porto."""
    hoje = today_dt.date()
    amanha = hoje + datetime.timedelta(days=1)
    out = {"data_hoje": hoje.isoformat(), "data_amanha": amanha.isoformat(),
           "hoje": {}, "amanha": {}, "porto": {},
           "dias_uteis_verificados": 0, "dias_uteis_sem_servico": {}}
    try:
        out["hoje"] = viagens_ativas(conn, hoje)
        out["amanha"] = viagens_ativas(conn, amanha)
    except sqlite3.Error as err:
        log(f"AVISO: verificação de viagens falhou: {err}")
    # Dias úteis (sem feriados) dos próximos 7 dias em que cada operador não tem nenhuma viagem.
    # Apanha ficheiros que dizem ser válidos mas cujo horário de semana já acabou.
    try:
        com_viagens = {r[0] for r in conn.execute("SELECT DISTINCT feed_id FROM trips")}
        uteis, sem = 0, {}
        for k in range(7):
            dia = hoje + datetime.timedelta(days=k)
            if dia.weekday() >= 5 or feriado_nacional(dia):
                continue
            uteis += 1
            ativos = viagens_ativas(conn, dia)
            for fid in com_viagens:
                if not ativos.get(fid):
                    sem[fid] = sem.get(fid, 0) + 1
        out["dias_uteis_verificados"] = uteis
        out["dias_uteis_sem_servico"] = sem
        # Empresas dentro de um ficheiro com várias (UNIR, Carris Metropolitana): a 24/12/2026 Gaia e Espinho ficaram sem nenhuma
        # viagem nos dias úteis e o total da UNIR (5500 viagens) não o deixava ver
        empresas = {}
        for fid in FEEDS_COM_VARIOS_OPERADORES:
            for k in range(-1, CM_HORARIOS_DIAS if fid == "cmh" else 12):
                dia = hoje + datetime.timedelta(days=k)
                if dia.weekday() >= 5 or feriado_nacional(dia):
                    continue
                on = {}
                for sid, n in viagens_por_servico(conn, fid, dia):
                    m = re.match(r"^\[[^\]]*\]\[([^\]]*)\]", sid or "")
                    if m:
                        on[m.group(1)] = on.get(m.group(1), 0) + n
                for (op,) in conn.execute("SELECT DISTINCT substr(service_id, instr(service_id, '][') + 2, instr(substr(service_id, instr(service_id, '][') + 2), ']') - 1)"
                                          " FROM trips WHERE feed_id = ? AND service_id LIKE '[%][%]%'", (fid,)):
                    if not on.get(op):
                        empresas.setdefault(f"{fid} {op}", []).append(dia.isoformat())
        out["empresas_sem_dia_util"] = empresas
        for nome, dias in sorted(empresas.items()):
            log(f"AVISO: {nome} sem nenhuma viagem em {', '.join(dias)}")
        for fid, n in sorted(sem.items()):
            if uteis >= 3 and n >= uteis - 1:
                log(f"AVISO: {fid} não tem viagens em {n} dos {uteis} dias úteis dos próximos 7 dias")
    except sqlite3.Error as err:
        log(f"AVISO: verificação dos dias úteis falhou: {err}")
    try:
        util = next(d for d in (hoje + datetime.timedelta(days=k) for k in range(1, 15)) if d.weekday() < 5 and not feriado_nacional(d))
        out["repetidas"] = viagens_repetidas(conn, util)
        for fid, (n, total) in sorted(out["repetidas"].items()):
            log(f"AVISO: {fid} com {n} viagens repetidas em {total} a {util.isoformat()}: o mesmo horário entrou duas vezes?")
    except (sqlite3.Error, StopIteration) as err:
        log(f"AVISO: verificação das viagens repetidas falhou: {err}")
    for fid in ("stcp", "metro_porto"):
        try:
            ymd = hoje.strftime("%Y%m%d")
            out["porto"][fid] = {
                "calendar": [dict(zip(["service", "inicio", "fim", "seg", "ter", "qua", "qui", "sex", "sab", "dom"], r))
                             for r in conn.execute(
                                 "SELECT service_id, start_date, end_date, monday, tuesday, wednesday, thursday, friday,"
                                 " saturday, sunday FROM calendar WHERE feed_id = ? ORDER BY end_date DESC LIMIT 12", (fid,))],
                "datas_soltas": dict(zip(["primeira", "ultima", "total"], conn.execute(
                    "SELECT MIN(date), MAX(date), COUNT(*) FROM calendar_dates WHERE feed_id = ?", (fid,)).fetchone())),
                "servicos_com_data_hoje": [r[0] for r in conn.execute(
                    "SELECT service_id FROM calendar_dates WHERE feed_id = ? AND date = ? AND exception_type = 1 LIMIT 12",
                    (fid, ymd))],
                "viagens_por_servico": [dict(zip(["service", "viagens"], r)) for r in conn.execute(
                    "SELECT service_id, COUNT(*) FROM trips WHERE feed_id = ? GROUP BY service_id ORDER BY 2 DESC LIMIT 12",
                    (fid,))],
            }
        except sqlite3.Error as err:
            out["porto"][fid] = {"erro": str(err)}
    for fid in ("stcp", "metro_porto"):
        log(f"Verificação {fid}: {out['hoje'].get(fid, 0)} viagens hoje, {out['amanha'].get(fid, 0)} amanhã")
    return out


PREFIXO_ANTERIOR = "ant~"  # viagens do horário anterior que ficam até o novo começar


def manter_ate_o_novo_comecar(conn, today_dt, prev_db=None):
    """O operador publicou um ficheiro que só começa daqui a uns dias: até lá vale o horário anterior.

    A 29/12/2026 o Barreiro trocou o ficheiro de 2026 pelo de 2027 e ficava sem um único autocarro a 30 e 31/12; no fim do ano
    fazem todos o mesmo. As viagens desses dias vêm da base publicada ontem, com outro nome («ant~») para não chocarem com as
    novas, e desaparecem sozinhas quando o horário novo começa. Devolve {feed: [dias]}."""
    prev_db = prev_db or PREV_DB
    if not os.path.exists(prev_db):
        return {}
    comeca = dict(conn.execute("""SELECT feed_id, MIN(d) FROM (
        SELECT feed_id, start_date AS d FROM calendar UNION ALL
        SELECT feed_id, date AS d FROM calendar_dates WHERE exception_type = 1) GROUP BY feed_id"""))
    dias = [datetime.datetime.strptime(y, "%Y%m%d").date() for y, _ in window_days(today_dt)]
    atrasados = {f: [d for d in dias if d.strftime("%Y%m%d") < c] for f, c in comeca.items()}
    atrasados = {f: ds for f, ds in atrasados.items() if ds}
    if not atrasados:
        return {}
    feito = {}
    prev = sqlite3.connect(prev_db)
    try:
        for fid, ds in sorted(atrasados.items()):
            por_dia = {}
            for d in ds:
                servicos = [sid for sid, n in viagens_por_servico(prev, fid, d) if n]
                if servicos:
                    por_dia[d.strftime("%Y%m%d")] = servicos
            if not por_dia:
                continue

            def renomear(x):
                """tcb_barreiro:123 -> tcb_barreiro:ant~123 (e o serviço, que pode não ter o nome da rede à frente)."""
                x = str(x)
                cab, resto = (f"{fid}:", x[len(fid) + 1:]) if x.startswith(f"{fid}:") else ("", x)
                return x if resto.startswith(PREFIXO_ANTERIOR) else f"{cab}{PREFIXO_ANTERIOR}{resto}"

            servicos = sorted({x for l in por_dia.values() for x in l})
            marcas = ",".join("?" * len(servicos))
            viagens = [r[0] for r in prev.execute(f"SELECT trip_id FROM trips WHERE feed_id = ? AND service_id IN ({marcas})", (fid, *servicos))]
            querem = set(viagens)

            def copiar(tabela, onde="feed_id = ?", params=(fid,), trocar=(), so_viagens=False, sem=()):
                aqui = [r[1] for r in conn.execute(f"PRAGMA table_info({tabela})") if r[1] not in sem]
                la = {r[1] for r in prev.execute(f"PRAGMA table_info({tabela})")}
                cols = [c for c in aqui if c in la]
                linhas = []
                for r in prev.execute(f"SELECT {', '.join(cols)} FROM {tabela} WHERE {onde}", params):
                    reg = dict(zip(cols, r))
                    if so_viagens and reg["trip_id"] not in querem:
                        continue
                    for c in trocar:
                        reg[c] = renomear(reg[c])
                    linhas.append(tuple(reg[c] for c in cols))
                conn.executemany(f"INSERT OR IGNORE INTO {tabela} ({', '.join(cols)}) VALUES ({', '.join('?' * len(cols))})", linhas)
                return len(linhas)

            for tabela in ("stops", "routes", "shapes"):  # o que o ficheiro novo já traz fica como ele o traz
                copiar(tabela)
            copiar("trips", so_viagens=True, trocar=("trip_id", "service_id"))
            copiar("stop_times", so_viagens=True, trocar=("trip_id",), sem=("id",))
            copiar("frequencies", so_viagens=True, trocar=("trip_id",), sem=("id",))
            conn.executemany("INSERT INTO calendar_dates (feed_id, service_id, date, exception_type) VALUES (?, ?, ?, 1)",
                             [(fid, renomear(sid), y) for y, l in por_dia.items() for sid in l])
            conn.commit()
            feito[fid] = sorted(por_dia)
            log(f"  {fid}: o ficheiro novo só começa a {ymd_to_iso(comeca[fid])}; até lá ficam {len(viagens)} viagens do horário anterior "
                f"({', '.join(ymd_to_iso(y) for y in sorted(por_dia))})")
    finally:
        prev.close()
    return feito


def main():
    global COPIAS_ATIVAS, DIAS_PREENCHIDOS
    COPIAS_ATIVAS = True
    DIAS_PREENCHIDOS = []
    started = time.time()
    today_dt = datetime.datetime.now(LISBON).replace(tzinfo=None)
    if os.environ.get("PAROU_SIMULAR_DIA"):  # só em ensaios (main.yml recusa-o na base verdadeira)
        today_dt = datetime.datetime.fromisoformat(os.environ["PAROU_SIMULAR_DIA"]).replace(hour=6)
    log(f"PAROU.PT - construção da base de dados ({today_dt:%Y-%m-%d})")

    for path in (OUT_DB, OUT_GZ):
        if os.path.exists(path):
            os.remove(path)

    ler_festivos(today_dt.date())
    have_prev = load_previous()
    conn = sqlite3.connect(OUT_DB)
    conn.execute("PRAGMA journal_mode = MEMORY")
    conn.execute("PRAGMA synchronous = OFF")
    conn.execute("PRAGMA temp_store = MEMORY")
    conn.execute("PRAGMA cache_size = -200000")
    conn.executescript(SCHEMA_TABLES)

    catalog = load_catalog(today_dt.date())
    feeds = []
    for seed in SEED_FEEDS:
        feed = dict(seed)
        mirror = catalog_mirror(catalog, seed.get("mdb", []), seed.get("mdb_exclude"))
        if mirror and not feed.get("mirror"):
            feed["mirror"] = mirror
        feeds.append(feed)
    seed_urls = {f.get("url") for f in SEED_FEEDS if f.get("url")}
    seen_ids = {f["id"] for f in feeds}
    for feed in discovered_feeds(catalog, seed_urls):
        if feed["id"] not in seen_ids:
            feeds.append(feed)
            seen_ids.add(feed["id"])

    log(f"Operadores a carregar: {len(feeds)} + Carris Metropolitana (API) + UNIR (AMP)")
    results = []
    for i, feed in enumerate(feeds, 1):
        log(f"[{i}/{len(feeds)}] {feed['operator_name']}")
        results.append(processar_com_prazo(conn, feed, today_dt, have_prev))
    results.append(process_carris_metropolitana(conn, have_prev))
    process_horarios_cm(conn, today_dt)
    results.append(process_unir(conn))
    process_horarios_unir(conn, today_dt)  # depois das paragens da UNIR: liga-se a elas

    # Andante: zonas, anéis e preços oficiais (andante.pt), para a app dizer que título comprar em cada trajeto no Porto.
    # Se o site falhar, ficam os de ontem (com a data em que foram obtidos).
    estado_andante = None
    try:
        if have_prev:
            try:
                conn.execute("ATTACH DATABASE ? AS prev", (PREV_DB,))
            except sqlite3.OperationalError:
                pass
        estado_andante = andante.gravar(conn, log=log)
    except Exception as e:  # noqa: BLE001
        log(f"AVISO: Andante ficou de fora ({str(e)[:120]}); a app não mostra títulos nem preços")

    try:
        conn.execute("DETACH DATABASE prev")
    except sqlite3.Error:
        pass

    ate_ao_novo = {}
    if have_prev:
        try:
            ate_ao_novo = manter_ate_o_novo_comecar(conn, today_dt)
        except Exception as e:  # noqa: BLE001
            conn.rollback()
            log(f"AVISO: não deu para manter os horários anteriores até os novos começarem ({str(e)[:160]})")

    log("A criar índices...")
    conn.executescript(SCHEMA_INDEXES)
    metro_especiais.aplicar(conn, today_dt.date(), lambda u: http_get(u)[1], log=log)  # PDFs do operador para dias de greve ou obras (antes de juntar a F e a A)
    try:
        metro_f.juntar(conn, log=log)  # a F segue até Senhor de Matosinhos: é o mesmo metro que o horário publica também como A
    except Exception as e:  # noqa: BLE001
        conn.rollback()
        log(f"AVISO: a linha F do Metro do Porto ficou até à Senhora da Hora ({str(e)[:160]})")
    completar_destinos(conn)
    try:
        try:
            esquecidas = festivos.linhas_em_falta(conn, "carris", today_dt.date(), festivos.linhas_da_carris(), log=log)
        except Exception as e:  # noqa: BLE001
            esquecidas = []
            log(f"AVISO: carreiras em falta da Carris por ver ({str(e)[:160]})")
        # as esquecidas primeiro: põem o dia normal, e só depois as regras do dia o encurtam
        festivos.aplicar(conn, today_dt.date(), esquecidas + REGRAS_FESTIVOS, log=log)
        conn.execute("INSERT OR REPLACE INTO app_state (key, value) VALUES ('horarios_festivos', ?)",
                     (json.dumps(festivos.resumo_para_app(REGRAS_FESTIVOS, today_dt.date()), ensure_ascii=False),))
        conn.commit()
    except Exception as e:  # noqa: BLE001
        conn.rollback()
        log(f"AVISO: horários festivos por aplicar ({str(e)[:160]}); ficam os publicados pelos operadores")
    extras = carregar_desenhos_extra()
    if extras:
        log(f"Desenhos extra ligados: {aplicar_desenhos_extra(conn, extras)}")
        try:
            n = metro_f.desenhar(conn, codificar_polilinha, descodificar_polilinha,
                                 lambda ids: (lambda p: descodificar_polilinha(p) if p else None)(extras["caminhos"].get(chave_padrao(ids))))
            if n:
                log(f"Linha F do Metro do Porto: desenho até Matosinhos em {n} viagens")
            n = metro_f.desenhar_parciais(conn, codificar_polilinha, descodificar_polilinha)
            if n:
                log(f"Metro do Porto: desenho de {n} viagens que só fazem parte da linha")
        except Exception as e:  # noqa: BLE001
            conn.rollback()
            log(f"AVISO: linha F do Metro do Porto sem desenho novo ({str(e)[:120]})")
    locais = carregar_locais()
    if locais:
        try:
            log(f"Locais gravados na base: {gravar_locais(conn, locais)}")
        except sqlite3.Error as e:
            log(f"AVISO: não deu para gravar os locais ({e}); a base sai sem eles")
            conn.rollback()
            conn.execute("DROP TABLE IF EXISTS locais")
            conn.execute("DROP TABLE IF EXISTS locais_fts")

    log(f"Caminhos a pé (mosaicos): {juntar_caminhos_a_pe(conn)}")

    ok = [r for r in results if r.get("status") == "OK"]
    built_at = now_iso()
    conn.execute("INSERT OR REPLACE INTO app_state (key, value) VALUES (?, ?)", (
        "ingestion_progress", json.dumps({
            "isLoading": False, "totalOperators": len(results), "loadedOperators": len(ok),
            "currentOperator": "", "currentFeedId": "", "message": "Todos os operadores carregados",
            "updatedAt": built_at,
        }, ensure_ascii=False)))
    conn.execute("INSERT OR REPLACE INTO app_state (key, value) VALUES (?, ?)",
                 ("dataset_built_at", json.dumps(built_at)))
    conn.commit()
    conn.execute("ANALYZE")
    conn.commit()
    conn.execute("PRAGMA journal_mode = DELETE")
    conn.execute("VACUUM")
    totals = conn.execute(
        "SELECT (SELECT COUNT(*) FROM routes), (SELECT COUNT(*) FROM stops), (SELECT COUNT(*) FROM trips),"
        " (SELECT COUNT(*) FROM stop_times)").fetchone()
    integrity = conn.execute("PRAGMA quick_check").fetchone()[0]
    saude = verificar_saude(conn, today_dt)
    formas_por_operador = {r[0]: {"viagens": r[1], "com_desenho": r[2] or 0} for r in conn.execute(
        "SELECT feed_id, COUNT(*), SUM(shape_id IS NOT NULL) FROM trips GROUP BY feed_id")}
    for fid, n in conn.execute("SELECT feed_id, COUNT(*) FROM shapes GROUP BY feed_id"):
        formas_por_operador.setdefault(fid, {"viagens": 0, "com_desenho": 0})["desenhos"] = n
    formas_bytes = conn.execute("SELECT COALESCE(SUM(LENGTH(pontos)), 0) FROM shapes").fetchone()[0]
    unir_com_desenho = conn.execute("SELECT COUNT(*) FROM route_shapes").fetchone()[0]
    conn.close()

    if integrity != "ok":
        log(f"ERRO: a base de dados final não passou a verificação ({integrity}). Não vou publicar.")
        sys.exit(1)
    if totals[1] < 1000:
        log("ERRO: menos de 1000 paragens no total. Algo correu mal. Não vou publicar.")
        sys.exit(1)

    with open(OUT_DB, "rb") as src, gzip.open(OUT_GZ, "wb", compresslevel=6) as dst:
        shutil.copyfileobj(src, dst)

    hoje = today_dt.date()
    validades = {r.get("id"): estado_validade(r.get("valid_until"), hoje) for r in results}

    manifest = {
        "built_at": built_at,
        "db_bytes": os.path.getsize(OUT_DB),
        "gz_bytes": os.path.getsize(OUT_GZ),
        "totals": {"lines": totals[0], "stops": totals[1], "trips": totals[2], "stop_times": totals[3],
                   "operators": len(results), "operators_ok": len(ok),
                   "operators_desatualizados": sum(1 for e, _ in validades.values() if e == "caducado")},
        "feeds": [{
            "id": r.get("id"), "operator_name": r.get("operator_name"), "status": r.get("status"),
            "lines": r.get("lines_count") or 0, "stops": r.get("stops_count") or 0,
            "trips": r.get("trips_count") or 0, "valid_until": r.get("valid_until"),
            "validade": validades[r.get("id")][0], "dias_validade": validades[r.get("id")][1],
            "horario_prolongado": bool(r.get("_prolongado")),
            "url": r.get("url"), "last_error": r.get("last_error"),
            "servicos_associados": r.get("_aliases") or None,
            "servicos_sem_calendario": r.get("_sem_calendario") or None,
            "viagens_hoje": saude["hoje"].get(r.get("id"), 0),
            "viagens_amanha": saude["amanha"].get(r.get("id"), 0),
            "dias_uteis_sem_servico": saude["dias_uteis_sem_servico"].get(r.get("id"), 0),
        } for r in results],
        "desenhos": {"bytes": formas_bytes, "por_operador": formas_por_operador, "unir_linhas_com_desenho": unir_com_desenho},
        "festivos": {"lidas": LEITURA_FESTIVOS["lidas"], "por_ler": LEITURA_FESTIVOS["por_ler"], "falhas": LEITURA_FESTIVOS["falhas"]},
        "empresas_sem_dia_util": saude.get("empresas_sem_dia_util") or {},
        "viagens_repetidas": saude.get("repetidas") or {},
        "dias_preenchidos": list(DIAS_PREENCHIDOS),
        "horario_anterior_ate_ao_novo": ate_ao_novo,
        "verificacao": {"data_hoje": saude["data_hoje"], "data_amanha": saude["data_amanha"],
                        "dias_uteis_verificados": saude["dias_uteis_verificados"],
                        "porto": saude["porto"]},
        "andante": {k: v for k, v in (estado_andante or {}).items() if k != "precos"} | (
            {"precos_em_vigor_desde": estado_andante["precos"].get("em_vigor_desde"),
             "precos_obtidos": estado_andante["precos"].get("obtidos"),
             "z2": estado_andante["precos"]["simples"].get(2) or estado_andante["precos"]["simples"].get("2")}
            if estado_andante and estado_andante.get("precos") else {}),
        "duration_s": int(time.time() - started),
    }
    with open(OUT_MANIFEST, "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, ensure_ascii=False, indent=2)

    log("")
    log(f"Concluído em {manifest['duration_s']} s: {len(ok)}/{len(results)} operadores OK, "
        f"{totals[0]} linhas, {totals[1]} paragens, {totals[3]} horários.")
    for fid, v in sorted(formas_por_operador.items()):
        if v.get("viagens"):
            log(f"  desenhos {fid}: {v['com_desenho']}/{v['viagens']} viagens com percurso desenhado ({v.get('desenhos', 0)} desenhos)")
    log(f"Desenhos dos percursos: {formas_bytes // 1024} KB de texto")
    log(f"gtfs.db: {manifest['db_bytes'] // 1048576} MB | gtfs.db.gz: {manifest['gz_bytes'] // 1048576} MB")
    if manifest["db_bytes"] > 900 * 1048576:
        log("AVISO: a base de dados tem mais de 900 MB; a app vai precisar de bastante memória.")


if __name__ == "__main__":
    main()
