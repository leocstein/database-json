"""
src/db_sei.py

CRUD para gerenciar src/data/db.json (processos SEI e termos de responsabilidade).
O arquivo db.json será criado automaticamente em src/data quando necessário.
"""

from typing import List, Dict, Any, Optional
import json
import uuid
from datetime import datetime, date, timedelta, timezone
from pathlib import Path

# caminho padrão do arquivo JSON: pasta data dentro do mesmo diretório do módulo src/db_sei.py
DB_PATH_DEFAULT = Path(__file__).parent / "data" / "db.json"

# período máximo de acesso em anos
MAX_ACCESS_YEARS = 2

# ---------------- Helpers internos ----------------

def _now_iso() -> str:
    """Retorna timestamp UTC ISO8601 sem microssegundos com timezone (ex: 2025-10-20T20:00:00+00:00)."""
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()

def _parse_date(d: str) -> date:
    """Converte string 'YYYY-MM-DD' para objeto date do Python.
    Lança ValueError se o formato estiver incorreto.
    """
    return datetime.strptime(d, "%Y-%m-%d").date()

def _ensure_db_file(path: Path) -> None:
    """Garante que a pasta e o arquivo existam; cria estrutura inicial se necessário.
    Se o arquivo existir mas não contiver as chaves esperadas, corrige adicionando defaults.
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        initial = {"processes": [], "databases": []}
        path.write_text(json.dumps(initial, indent=2, ensure_ascii=False), encoding="utf-8")
    else:
        # se existir, tenta carregar e garantir chaves padrão
        try:
            raw = path.read_text(encoding="utf-8").strip()
            if not raw:
                # arquivo vazio -> sobrescrever com estrutura inicial
                initial = {"processes": [], "databases": []}
                path.write_text(json.dumps(initial, indent=2, ensure_ascii=False), encoding="utf-8")
            else:
                data = json.loads(raw)
                modified = False
                if not isinstance(data, dict):
                    data = {"processes": [], "databases": []}
                    modified = True
                else:
                    if "processes" not in data:
                        data["processes"] = []
                        modified = True
                    if "databases" not in data:
                        data["databases"] = []
                        modified = True
                if modified:
                    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        except (json.JSONDecodeError, OSError):
            # se leitura/parsing falhar, reescreve a estrutura inicial para recuperar
            initial = {"processes": [], "databases": []}
            path.write_text(json.dumps(initial, indent=2, ensure_ascii=False), encoding="utf-8")

def _load(path: Path) -> Dict[str, Any]:
    """Carrega e retorna o conteúdo do db.json como dicionário Python, garantindo chaves padrão."""
    _ensure_db_file(path)
    data = json.loads(path.read_text(encoding="utf-8"))
    # garantir chaves mesmo se outro código alterar o arquivo entre leituras
    if "processes" not in data or not isinstance(data["processes"], list):
        data["processes"] = []
    if "databases" not in data or not isinstance(data["databases"], list):
        data["databases"] = []
    return data

def _save(path: Path, data: Dict[str, Any]) -> None:
    """Serializa o dicionário para JSON e grava no arquivo."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")

def _generate_id(prefix: Optional[str] = None) -> str:
    """Gera um id único baseado em UUID. Opcionalmente adiciona um prefixo."""
    return f"{prefix + '-' if prefix else ''}{uuid.uuid4().hex}"

def _validate_term_dates(start_iso: str, end_iso: str) -> None:
    """Valida consistência das datas e garante período máximo (MAX_ACCESS_YEARS)."""
    s = _parse_date(start_iso)
    e = _parse_date(end_iso)
    if e < s:
        raise ValueError("end_date deve ser igual ou posterior a start_date")
    max_end = s + timedelta(days=365 * MAX_ACCESS_YEARS)
    if e > max_end:
        raise ValueError(f"Período de acesso não pode exceder {MAX_ACCESS_YEARS} anos a partir de start_date")

# ---------------- API pública: carregamento e salvamento ----------------

def _resolve_path(path: Optional[str]) -> Path:
    """Resolve caminho passado ou retorna o padrão DB_PATH_DEFAULT."""
    return Path(path) if path else DB_PATH_DEFAULT

def load_db(path: Optional[str] = None) -> Dict[str, Any]:
    """Carrega e retorna o conteúdo do DB a partir do caminho informado ou padrão."""
    p = _resolve_path(path)
    return _load(p)

def save_db(data: Dict[str, Any], path: Optional[str] = None) -> None:
    """Salva o dicionário no arquivo DB especificado ou no padrão."""
    p = _resolve_path(path)
    _save(p, data)

# ---------------- Processos (CRUD) ----------------

def list_processes(path: Optional[str] = None) -> List[Dict[str, Any]]:
    db = load_db(path)
    return db.get("processes", [])

def get_process(process_id: str, path: Optional[str] = None) -> Optional[Dict[str, Any]]:
    db = load_db(path)
    for proc in db.get("processes", []):
        if proc["id"] == process_id:
            return proc
    return None

def create_process(sei_number: str, title: str, metadata: Optional[Dict[str, Any]] = None, path: Optional[str] = None) -> Dict[str, Any]:
    """Cria um novo processo e persiste no arquivo. Garante estrutura do DB antes de operar."""
    p = _resolve_path(path)
    db = _load(p)
    proc = {
        "id": _generate_id("proc"),
        "sei_number": sei_number,
        "title": title,
        "created_at": _now_iso(),
        "terms": [],
        "metadata": metadata or {}
    }
    db["processes"].append(proc)
    _save(p, db)
    return proc

def update_process(process_id: str, updates: Dict[str, Any], path: Optional[str] = None) -> Dict[str, Any]:
    p = _resolve_path(path)
    db = _load(p)
    for i, proc in enumerate(db.get("processes", [])):
        if proc["id"] == process_id:
            proc.update(updates)
            db["processes"][i] = proc
            _save(p, db)
            return proc
    raise KeyError("Process not found")

def delete_process(process_id: str, path: Optional[str] = None) -> None:
    p = _resolve_path(path)
    db = _load(p)
    procs = db.get("processes", [])
    new_procs = [pobj for pobj in procs if pobj["id"] != process_id]
    if len(new_procs) == len(procs):
        raise KeyError("Process not found")
    db["processes"] = new_procs
    _save(p, db)

# ---------------- Termos de responsabilidade (CRUD) ----------------

def create_term(process_id: str,
                interessado: str,
                unidade: str,
                bases: List[str],
                start_date: str,
                end_date: str,
                signed_by: Optional[Dict[str, bool]] = None,
                path: Optional[str] = None) -> Dict[str, Any]:
    _validate_term_dates(start_date, end_date)
    p = _resolve_path(path)
    db = _load(p)
    proc = next((pr for pr in db.get("processes", []) if pr["id"] == process_id), None)
    if not proc:
        raise KeyError("Process not found")
    term = {
        "id": _generate_id("term"),
        "interessado": interessado,
        "unidade": unidade,
        "bases": bases,
        "start_date": start_date,
        "end_date": end_date,
        "signed_by": {"solicitante": False, "coordenador": False, "diretor": False},
        "signed_at": {},
        "status": _compute_status(start_date, end_date)
    }
    if signed_by:
        for k, v in signed_by.items():
            if k in term["signed_by"]:
                term["signed_by"][k] = bool(v)
                if v:
                    term["signed_at"][k] = _now_iso()
    proc["terms"].append(term)
    _save(p, db)
    return term

def update_term(process_id: str, term_id: str, updates: Dict[str, Any], path: Optional[str] = None) -> Dict[str, Any]:
    p = _resolve_path(path)
    db = _load(p)
    proc = next((pr for pr in db.get("processes", []) if pr["id"] == process_id), None)
    if not proc:
        raise KeyError("Process not found")
    for i, term in enumerate(proc["terms"]):
        if term["id"] == term_id:
            if "start_date" in updates or "end_date" in updates:
                start = updates.get("start_date", term["start_date"])
                end = updates.get("end_date", term["end_date"])
                _validate_term_dates(start, end)
                term["start_date"] = start
                term["end_date"] = end
                term["status"] = _compute_status(start, end)
            if "signed_by" in updates:
                for k, v in updates["signed_by"].items():
                    if k in term["signed_by"]:
                        if v and not term["signed_by"].get(k):
                            term["signed_at"][k] = _now_iso()
                        term["signed_by"][k] = bool(v)
            for key in ("interessado", "unidade", "bases", "status"):
                if key in updates:
                    term[key] = updates[key]
            proc["terms"][i] = term
            _save(p, db)
            return term
    raise KeyError("Term not found")

def delete_term(process_id: str, term_id: str, path: Optional[str] = None) -> None:
    p = _resolve_path(path)
    db = _load(p)
    proc = next((pr for pr in db.get("processes", []) if pr["id"] == process_id), None)
    if not proc:
        raise KeyError("Process not found")
    new_terms = [t for t in proc["terms"] if t["id"] != term_id]
    if len(new_terms) == len(proc["terms"]):
        raise KeyError("Term not found")
    proc["terms"] = new_terms
    _save(p, db)

# ---------------- Consultas e utilitários ----------------

def _compute_status(start_iso: str, end_iso: str) -> str:
    today = date.today()
    s = _parse_date(start_iso)
    e = _parse_date(end_iso)
    if today < s:
        return "scheduled"
    if s <= today <= e:
        return "active"
    return "expired"

def refresh_all_statuses(path: Optional[str] = None) -> None:
    p = _resolve_path(path)
    db = _load(p)
    changed = False
    for proc in db.get("processes", []):
        for t in proc.get("terms", []):
            new_status = _compute_status(t["start_date"], t["end_date"])
            if t.get("status") != new_status:
                t["status"] = new_status
                changed = True
    if changed:
        _save(p, db)

def terms_by_interessado(interessado: str, include_expired: bool = True, path: Optional[str] = None) -> List[Dict[str, Any]]:
    db = load_db(path)
    resultado = []
    for p in db.get("processes", []):
        for t in p.get("terms", []):
            if t["interessado"].lower() == interessado.lower():
                if include_expired or t["status"] != "expired":
                    resultado.append({**t, "process_id": p["id"], "process_sei": p.get("sei_number")})
    return resultado

def interessados_by_base(base_name: str, only_active: bool = True, path: Optional[str] = None) -> List[Dict[str, Any]]:
    db = load_db(path)
    resultado = []
    for p in db.get("processes", []):
        for t in p.get("terms", []):
            if base_name in t.get("bases", []):
                if not only_active or t.get("status") == "active":
                    resultado.append({
                        "interessado": t["interessado"],
                        "unidade": t["unidade"],
                        "start_date": t["start_date"],
                        "end_date": t["end_date"],
                        "status": t["status"],
                        "term_id": t["id"],
                        "process_id": p["id"]
                    })
    return resultado

def upcoming_expirations(days: int = 30, path: Optional[str] = None) -> List[Dict[str, Any]]:
    db = load_db(path)
    today = date.today()
    limit = today + timedelta(days=days)
    resultado = []
    for p in db.get("processes", []):
        for t in p.get("terms", []):
            e = _parse_date(t["end_date"])
            if today <= e <= limit:
                resultado.append({
                    "interessado": t["interessado"],
                    "end_date": t["end_date"],
                    "days_left": (e - today).days,
                    "status": t.get("status", _compute_status(t["start_date"], t["end_date"])),
                    "term_id": t["id"],
                    "process_id": p["id"]
                })
    return resultado

# ---------------- Gerenciamento da lista de bases ----------------

def add_database(name: str, path: Optional[str] = None) -> None:
    p = _resolve_path(path)
    db = _load(p)
    if name not in db.get("databases", []):
        db["databases"].append(name)
        _save(p, db)

def list_databases(path: Optional[str] = None) -> List[str]:
    db = load_db(path)
    return db.get("databases", [])

# ---------------- Execução direta para demonstração ----------------

if __name__ == "__main__":
    # demonstração rápida usando o caminho padrão (src/data/db.json ao lado deste módulo)
    #p = create_process("SEI-0002", "Pesquisa Demo")
    #print("Criado processo:", p["id"])
    #add_database("Base B")
    #term = create_term(p["id"], "Mateus Alves", "Unidade Y", ["Base B"], "2024-10-30", "2025-10-30")
    #print("Criado termo:", term["id"])
    print("Termos para João Silva:", len(terms_by_interessado("João Silva")))
    print("Termos para Mateus Alves:", len(terms_by_interessado("Mateus Alves")))
    # mostra próximas expirações em 90 dias
    expirings = upcoming_expirations(90, path=str(DB_PATH_DEFAULT))
    print("Próximas expirações (90 dias):", expirings)
    print("Interessados Base A: ", interessados_by_base("Base A", only_active=False))
    