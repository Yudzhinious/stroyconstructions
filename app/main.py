import json
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import db
from .calc_wood import TensionInput, calculate_wood_tension
from .reports import generate_wood_tension_pdf

logging.basicConfig(level=logging.INFO)
log = logging.getLogger("stroytech")


@asynccontextmanager
async def lifespan(app: FastAPI):
    db.pool.open()
    yield
    db.pool.close()


app = FastAPI(title="ЦП «Расчет строительных конструкций»", lifespan=lifespan)


@app.get("/health")
def health():
    try:
        with db.pool.connection(timeout=2) as conn:
            conn.execute("SELECT 1")
    except Exception:
        log.exception("База данных недоступна")
        raise HTTPException(status_code=503, detail="db unavailable")
    return {"status": "ok"}


# 1. API получения справочников (НСИ)
@app.get("/api/nsi/wood")
def get_wood_nsi():
    try:
        with db.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT code, name, ft0k_mpa, gamma_m FROM wood_materials ORDER BY sort_order")
                materials = [
                    {"code": r[0], "name": r[1], "ft0k_mpa": float(r[2]), "gamma_m": float(r[3])}
                    for r in cur.fetchall()
                ]

                cur.execute("SELECT service_class, load_duration, load_duration_name, kmod FROM wood_kmod ORDER BY service_class, sort_order")
                kmods = [
                    {"service_class": r[0], "load_duration": r[1], "load_duration_name": r[2], "kmod": float(r[3])}
                    for r in cur.fetchall()
                ]

        return {"materials": materials, "kmod": kmods}
    except Exception:
        log.exception("Ошибка получения НСИ")
        raise HTTPException(status_code=500, detail="Ошибка загрузки справочников")


class WoodTensionRequest(BaseModel):
    n_kn: float = Field(..., ge=0)
    b_mm: float = Field(..., gt=0)
    h_mm: float = Field(..., gt=0)
    weakening_mm2: float = Field(default=0.0, ge=0)
    material: str
    service_class: int
    load_duration: str


# 2. Выполнение расчёта с сохранением в БД и возвратом calc_id
@app.post("/api/calc/wood/tension")
def calc_wood_tension_endpoint(req: WoodTensionRequest):
    try:
        with db.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT ft0k_mpa, gamma_m FROM wood_materials WHERE code = %s", (req.material,))
                mat_row = cur.fetchone()
                if not mat_row:
                    raise HTTPException(422, detail="Неизвестный класс древесины")
                ft0k, gamma_m = float(mat_row[0]), float(mat_row[1])

                cur.execute("SELECT kmod FROM wood_kmod WHERE service_class = %s AND load_duration = %s", (req.service_class, req.load_duration))
                kmod_row = cur.fetchone()
                if not kmod_row:
                    raise HTTPException(422, detail="Неверное сочетание условий нагрузки")
                kmod = float(kmod_row[0])
    except HTTPException:
        raise
    except Exception:
        log.exception("Ошибка выборки НСИ")
        raise HTTPException(500, detail="Ошибка базы данных при выборке норм")

    try:
        calc_input = TensionInput(
            n_kn=req.n_kn, b_mm=req.b_mm, h_mm=req.h_mm, weakening_mm2=req.weakening_mm2,
            ft0k_mpa=ft0k, kmod=kmod, gamma_m=gamma_m,
        )
    except Exception as e:
        raise HTTPException(422, detail=str(e))

    result = calculate_wood_tension(calc_input)

    calc_id = None
    try:
        with db.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute(
                    "INSERT INTO calculations (calc_type, input, result) VALUES (%s, %s, %s) RETURNING id",
                    ("wood.tension", json.dumps(calc_input.model_dump()), json.dumps(result.model_dump()))
                )
                calc_id = cur.fetchone()[0]
    except Exception:
        log.exception("Не удалось сохранить в историю")

    return {
        "calc_id": calc_id,
        "result": result.model_dump()
    }


# 3. Эндпоинт генерации и скачивания официального PDF-отчёта
@app.get("/api/calc/{calc_id}/pdf")
def download_pdf_report(calc_id: int):
    try:
        with db.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT input, result, created_at FROM calculations WHERE id = %s", (calc_id,))
                row = cur.fetchone()
                if not row:
                    raise HTTPException(404, detail="Расчёт с таким номером не найден")
                
                input_data = row[0] if isinstance(row[0], dict) else json.loads(row[0])
                result_data = row[1] if isinstance(row[1], dict) else json.loads(row[1])
                created_at_str = row[2].strftime("%d.%m.%Y %H:%M")
    except HTTPException:
        raise
    except Exception:
        log.exception("Ошибка чтения расчёта из базы")
        raise HTTPException(500, detail="Ошибка базы данных")

    pdf_bytes = generate_wood_tension_pdf(calc_id, input_data, result_data, created_at_str)

    filename = f"Report_Wood_Tension_ST-{calc_id:05d}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename={filename}"}
    )


# 4. API истории последних расчётов
@app.get("/api/history")
def get_history():
    try:
        with db.pool.connection() as conn:
            with conn.cursor() as cur:
                cur.execute("SELECT id, calc_type, input, result, created_at FROM calculations ORDER BY id DESC LIMIT 15")
                rows = cur.fetchall()
                return [
                    {
                        "id": r[0],
                        "calc_type": r[1],
                        "input": r[2] if isinstance(r[2], dict) else json.loads(r[2]),
                        "result": r[3] if isinstance(r[3], dict) else json.loads(r[3]),
                        "created_at": r[4].strftime("%d.%m.%Y %H:%M")
                    }
                    for r in rows
                ]
    except Exception:
        log.exception("Ошибка получения истории")
        raise HTTPException(500, detail="Ошибка загрузки истории")


app.mount("/", StaticFiles(directory="web", html=True), name="web")