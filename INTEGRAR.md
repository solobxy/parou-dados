# Integrar as fontes novas (ramo `cobertura`)

Duas fontes novas, só ficheiros novos. Ainda não estão ligadas: para entrarem nos dados é preciso alterar o
`construir_dados.py` em três sítios, como abaixo. Nada mais muda (servidor, app e workflows ficam iguais).

| Fonte | Região | Fonte oficial | Módulo | Teste |
|---|---|---|---|---|
| Atlantic Ferries (catamarã e ferry Setúbal ↔ Tróia) | Setúbal / Grândola | PDFs por época em https://www.atlanticferries.pt/ (datas no texto da página) | `atlantic_ferries.py` | `auditoria/test_atlantic_ferries.py` |
| Porto Santo Line (Lobo Marinho, Funchal ↔ Porto Santo) | Madeira | tabela dia a dia em https://reservasc.portosantoline.pt/pt/horarios/ (uma página por mês) | `porto_santo_line.py` | `auditoria/test_porto_santo_line.py` |

## 1. Imports (junto aos outros, ~linha 48)

```python
import atlantic_ferries
import porto_santo_line
```

## 2. `SEED_FEEDS` (por exemplo a seguir a `transtejo_soflusa`)

```python
    # Atlantic Ferries (Setúbal <-> Tróia): sem GTFS; PDFs por época na página inicial, datas de cada época no texto
    # ao lado do link. Paragens: pontos de embarque do OSM. Ver atlantic_ferries.py.
    {"id": "atlantic_ferries", "operator_name": "Atlantic Ferries (Setúbal – Tróia)", "mode": "Barco",
     "formato": "atlantic_ferries", "url": atlantic_ferries.PAGINA, "mdb": ["atlantic ferries"]},
    # Porto Santo Line (Funchal <-> Porto Santo): sem GTFS; tabela oficial dia a dia, uma página por mês. Ver
    # porto_santo_line.py.
    {"id": "porto_santo_line", "operator_name": "Porto Santo Line", "mode": "Barco",
     "formato": "porto_santo_line", "url": porto_santo_line.INDICE, "mdb": ["porto santo line"]},
```

## 3. Despacho por `formato` (junto ao bloco `if feed.get("formato") == "pdf_tuba":`)

```python
        if feed.get("formato") == "atlantic_ferries":
            # Horários em PDF (Atlantic Ferries): devolve já o GTFS montado
            t0 = time.time()
            try:
                body = atlantic_ferries.descarregar_e_converter(log=log, hoje=today_dt.date(), dias=WINDOW_DAYS + 3)
                yield feed["url"], body, 200, int((time.time() - t0) * 1000), None
            except Exception as err:  # noqa: BLE001
                errors.append(f"{feed['url']} -> {err}")
                log_fetch(conn, fid, feed["url"], 0, 0, 0, "Falha", str(err))
            return
        if feed.get("formato") == "porto_santo_line":
            # Horário dia a dia (Porto Santo Line): devolve já o GTFS montado
            t0 = time.time()
            try:
                body = porto_santo_line.descarregar_e_converter(log=log, hoje=today_dt.date(), dias=WINDOW_DAYS + 3)
                yield feed["url"], body, 200, int((time.time() - t0) * 1000), None
            except Exception as err:  # noqa: BLE001
                errors.append(f"{feed['url']} -> {err}")
                log_fetch(conn, fid, feed["url"], 0, 0, 0, "Falha", str(err))
            return
```

Se o workflow corre os testes de `auditoria/`, juntar:

```
python auditoria/test_atlantic_ferries.py
python auditoria/test_porto_santo_line.py
```

## Notas

- Os dois módulos só usam a biblioteca padrão; o da Atlantic Ferries precisa do `pdftotext` (poppler-utils), que o
  `pdf_vdl.py` já usa.
- Atlantic Ferries: só há PDFs de 2026 na página (16/12/2026). De 1 a 4 de janeiro de 2027 o conversor não tem
  horário (avisa no log com «dias sem horário publicado») até o operador pôr os PDFs de 2027; os nomes dos ficheiros
  e as datas vêm da página, por isso os de 2027 entram sozinhos. Se o formato do PDF mudar (número de colunas
  diferente de 1 ou 2 por margem), o conversor falha com erro em vez de inventar horas.
- Porto Santo Line: mês sem página = sem viagens (o navio pára para manutenção de 4 de janeiro a meados de fevereiro
  de 2027, e a página de fevereiro não existe). Duração 2h15 (FAQ oficial). Fuso `Atlantic/Madeira` (= Lisboa).
- `inventario_operadores.json` não foi alterado (ficheiro existente). Depois de integrar, as duas empresas podem
  passar para «tem» na lista de outras redes.
