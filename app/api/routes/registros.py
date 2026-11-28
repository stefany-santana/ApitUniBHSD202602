import random
import time

from fastapi import APIRouter, HTTPException

router = APIRouter()


@router.get("/registros")
def listar():
    time.sleep(random.uniform(0.01, 0.1))
    return [{"id": 1, "nome": "Exemplo"}]


@router.get("/registros/{id}")
def obter(id: int):
    time.sleep(random.uniform(0.02, 0.15))
    if id == 999:
        raise HTTPException(status_code=404, detail="Não encontrado")
    return {"id": id}


@router.get("/erro")
def erro():
    raise HTTPException(status_code=500, detail="Erro simulado")
