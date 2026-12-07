import os
import uuid
import json
import queue
import subprocess
import threading
from datetime import datetime
from typing import Dict, Any, List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.responses import StreamingResponse
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from app.config import DEFAULT_PROVIDER
from app.graph import db, _provider_kwargs
from models.llm_provider import get_llm_provider

# >>> PHASE 6: imports for the parked features
# import shutil
# from fastapi import UploadFile, File, Form
# from app.config import RESUMES_DIR, DB_PATH, CSV_PATH
# from app.graph import workflow
# from app.state import GraphState
# from agents.schema_resolver import SchemaResolverAgent
# from agents.knowledge_retriever import KnowledgeRetrieverAgent
# from agents.interview_question_agent import InterviewQuestionAgent
# from agents.evaluation_agent import EvaluationAgent
# from agents.storage_agent import StorageAgent
# <<< PHASE 6

app = FastAPI(title="Hirec Form Filler API", version="1.0.0")

# CORS setup for Vite frontend on port 5173
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# >>> PHASE 6: recruiting workflow, candidates, schemas, positions, employees, data reset
# class RunPayload(BaseModel):
#     thread_id: Optional[str] = None
#     run_id: Optional[str] = None
#     provider: Optional[str] = None
#     intent: Optional[str] = None
#     language: Optional[str] = "vi"
#     inputs: Dict[str, Any] = {}
#
# @app.post("/api/run")
# def run_workflow(payload: RunPayload):
#     """Starts or resumes a workflow run."""
#     thread_id = payload.thread_id or str(uuid.uuid4())
#     run_id = payload.run_id or f"RUN-{uuid.uuid4().hex[:8].upper()}"
#     provider = payload.provider or DEFAULT_PROVIDER
#
#     # Check if there is an existing run state in database to resume
#     existing_run = None
#     with db.get_connection() as conn:
#         cursor = conn.cursor()
#         cursor.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,))
#         row = cursor.fetchone()
#         if row:
#             existing_run = dict(row)
#
#     current_step_index = 0
#     merged_inputs = {}
#     if existing_run:
#         # Load accumulated results, inputs, and plan
#         plan = json.loads(existing_run["plan"] or "[]")
#         results = json.loads(existing_run["results"] or "{}")
#         status = existing_run["status"]
#         intent = existing_run["intent"]
#         try:
#             merged_inputs = json.loads(existing_run.get("inputs") or "{}")
#         except Exception:
#             merged_inputs = {}
#
#         current_step_index = existing_run.get("current_step_index", 0)
#
#         # Apply manual corrections if resuming from review states
#         if status == "waiting_for_profile_review":
#             if "corrected_profile" in payload.inputs:
#                 results["candidate_profile"] = payload.inputs["corrected_profile"]
#             try:
#                 current_step_index = plan.index("save_candidate")
#             except ValueError:
#                 pass
#             status = "executing"
#         elif status == "waiting_for_ai_extraction":
#             status = "executing"
#         elif status == "completed":
#             current_step_index = len(plan)
#     else:
#         plan = []
#         results = {}
#         status = "collecting_info"
#         intent = payload.intent
#         current_step_index = 0
#
#     merged_inputs.update(payload.inputs)
#     # Always override language from latest payload so UI switcher takes effect
#     merged_inputs["language"] = payload.language or "vi"
#
#     initial_state = GraphState(
#         thread_id=thread_id,
#         run_id=run_id,
#         provider=provider,
#         status=status,
#         intent=intent or "full_workflow",
#         missing_fields=[],
#         clarification_question="",
#         plan=plan,
#         current_step_index=current_step_index,
#         inputs=merged_inputs,
#         results=results,
#         audit_logs=[]
#     )
#
#     try:
#         # Execute workflow graph
#         final_state = workflow.invoke(initial_state)
#
#         # Format response
#         return {
#             "thread_id": final_state["thread_id"],
#             "run_id": final_state["run_id"],
#             "provider": final_state["provider"],
#             "status": final_state["status"],
#             "intent": final_state["intent"],
#             "missing_fields": final_state["missing_fields"],
#             "clarification_question": final_state["clarification_question"],
#             "plan": final_state["plan"],
#             "current_step_index": final_state["current_step_index"],
#             "inputs": final_state["inputs"],
#             "results": final_state["results"]
#         }
#     except Exception as e:
#         db.log_audit(thread_id, "FastAPI", f"API Route crash: {str(e)}", "ERROR")
#         raise HTTPException(status_code=500, detail=str(e))
#
# @app.post("/api/upload-resume")
# async def upload_resume(files: List[UploadFile] = File(...)):
#     """Uploads candidate resumes/documents and stores them locally."""
#     file_paths = []
#     filenames = []
#
#     for file in files:
#         # Ensure filename is secure
#         file_id = f"{uuid.uuid4().hex[:8]}_{file.filename}"
#         file_path = os.path.join(RESUMES_DIR, file_id)
#
#         try:
#             with open(file_path, "wb") as f:
#                 shutil.copyfileobj(file.file, f)
#             file_paths.append(file_path)
#             filenames.append(file.filename)
#         except Exception as e:
#             raise HTTPException(status_code=500, detail=f"Failed to save file {file.filename}: {str(e)}")
#
#     return {
#         "filenames": filenames,
#         "file_path": ",".join(file_paths),
#         "message": f"Successfully uploaded {len(files)} files."
#     }
#
# @app.get("/api/candidates")
# def get_candidates():
#     """Lists all candidates processed in the system."""
#     return db.list_candidates()
#
# @app.get("/api/candidates/{cand_id}")
# def get_candidate_details(cand_id: str):
#     """Retrieves a single candidate profile."""
#     cand = db.get_candidate(cand_id)
#     if not cand:
#         raise HTTPException(status_code=404, detail="Candidate not found.")
#     return cand
#
# @app.get("/api/evaluations")
# def get_evaluations():
#     """Lists candidate evaluations."""
#     return db.list_evaluations()
#
# @app.get("/api/audit-logs/{thread_id}")
# def get_logs(thread_id: str):
#     """Retrieves audit trail logs for a session thread."""
#     return db.get_audit_logs(thread_id)
#
# @app.get("/api/runs")
# def list_runs():
#     """Lists all execution runs."""
#     with db.get_connection() as conn:
#         cursor = conn.cursor()
#         cursor.execute("SELECT * FROM runs ORDER BY created_at DESC")
#         rows = cursor.fetchall()
#         runs_list = []
#         for row in rows:
#             run_data = dict(row)
#             try:
#                 run_data["plan"] = json.loads(run_data["plan"] or "[]")
#             except Exception:
#                 run_data["plan"] = []
#             try:
#                 run_data["results"] = json.loads(run_data["results"] or "{}")
#             except Exception:
#                 run_data["results"] = {}
#             try:
#                 run_data["inputs"] = json.loads(run_data["inputs"] or "{}")
#             except Exception:
#                 run_data["inputs"] = {}
#             runs_list.append(run_data)
#         return runs_list
#
# @app.get("/api/runs/{run_id}")
# def get_run_status(run_id: str):
#     """Fetches details of a specific execution run."""
#     with db.get_connection() as conn:
#         cursor = conn.cursor()
#         cursor.execute("SELECT * FROM runs WHERE run_id = ?", (run_id,))
#         row = cursor.fetchone()
#         if not row:
#             raise HTTPException(status_code=404, detail="Run not found.")
#
#         run_data = dict(row)
#         run_data["plan"] = json.loads(run_data["plan"] or "[]")
#         run_data["results"] = json.loads(run_data["results"] or "{}")
#         return run_data
#
# @app.get("/api/settings")
# def get_settings():
#     """Checks which LLM credentials are configured."""
#     return {
#         "openai_configured": bool(os.environ.get("OPENAI_API_KEY")),
#         "claude_configured": bool(os.environ.get("ANTHROPIC_API_KEY")),
#         "google_configured": bool(os.environ.get("GOOGLE_API_KEY")),
#         "ollama_configured": True,  # Always available locally if server is active
#         "default_provider": DEFAULT_PROVIDER
#     }
#
# # --- New Schema Management APIs ---
#
# @app.get("/api/schemas/candidate")
# def get_candidate_schema_api():
#     """Retrieves Candidate JSON schema."""
#     resolver = SchemaResolverAgent()
#     try:
#         return resolver.get_candidate_schema()
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
# @app.post("/api/schemas/candidate")
# def save_candidate_schema_api(schema: Dict[str, Any]):
#     """Saves Candidate JSON schema."""
#     path = "knowledge/schemas/candidate_profile.json"
#     try:
#         os.makedirs(os.path.dirname(path), exist_ok=True)
#         with open(path, "w", encoding="utf-8") as f:
#             json.dump(schema, f, indent=2)
#         return {"message": "Candidate schema updated successfully."}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
# @app.get("/api/schemas/evaluation")
# def get_evaluation_schema_api(position: Optional[str] = None):
#     """Retrieves Evaluation JSON schema, optionally for a specific position."""
#     resolver = SchemaResolverAgent()
#     try:
#         return resolver.get_evaluation_schema(position=position)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
# @app.post("/api/schemas/evaluation")
# def save_evaluation_schema_api(schema: Dict[str, Any], position: Optional[str] = None):
#     """Saves Evaluation JSON schema, optionally for a specific position."""
#     if position:
#         pos_clean = "".join([c for c in position.lower() if c.isalnum() or c in ("_", "-")]).strip()
#         path = f"knowledge/schemas/evaluation_form_{pos_clean}.json"
#     else:
#         path = "knowledge/schemas/evaluation_form.json"
#     try:
#         os.makedirs(os.path.dirname(path), exist_ok=True)
#         with open(path, "w", encoding="utf-8") as f:
#             json.dump(schema, f, indent=2)
#         return {"message": "Evaluation schema updated successfully."}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
# # --- New Candidate Question Generation API ---
#
# class QuestionsPayload(BaseModel):
#     position: str
#     provider: Optional[str] = None
#
# @app.post("/api/candidates/{cand_id}/questions")
# def get_candidate_questions(cand_id: str, payload: QuestionsPayload):
#     """Generates custom interview questions based on candidate profile and job position."""
#     cand = db.get_candidate(cand_id)
#     if not cand:
#         raise HTTPException(status_code=404, detail="Candidate not found.")
#
#     prov = payload.provider or DEFAULT_PROVIDER
#     llm = get_llm_provider(prov, **_provider_kwargs(prov))
#
#     retriever = KnowledgeRetrieverAgent()
#     jd = retriever.get_job_description(payload.position)
#     bank = retriever.get_question_bank(payload.position)
#
#     profile = cand.get("raw_profile", {})
#     if not profile:
#         profile = {
#             "full_name": cand.get("full_name"),
#             "email": cand.get("email"),
#             "phone": cand.get("phone"),
#             "tech_stack": cand.get("tech_stack"),
#             "years_experience": cand.get("years_experience"),
#             "japanese_level": cand.get("japanese_level"),
#             "project_experience": []
#         }
#
#     try:
#         question_agent = InterviewQuestionAgent(llm)
#         q_res = question_agent.generate_questions(profile, payload.position, jd, bank)
#         if "error" in q_res:
#             raise RuntimeError(q_res["error"])
#     except Exception as e:
#         raise HTTPException(
#             status_code=503,
#             detail=f"Failed to generate questions due to LLM Service failure: {str(e)}"
#         )
#
#     return {
#         "questions": q_res.get("questions", []),
#         "position": payload.position,
#         "candidate_id": cand_id,
#         "candidate_name": cand.get("full_name")
#     }
#
# # --- New Candidate Direct Evaluation API ---
#
# class EvaluationPayload(BaseModel):
#     interviewer_note: str
#     position: str
#     provider: Optional[str] = None
#
# @app.post("/api/candidates/{cand_id}/evaluate")
# def evaluate_candidate_api(cand_id: str, payload: EvaluationPayload):
#     """Evaluates candidate directly using interviewer feedback note and candidate profile."""
#     cand = db.get_candidate(cand_id)
#     if not cand:
#         raise HTTPException(status_code=404, detail="Candidate not found.")
#
#     prov = payload.provider or DEFAULT_PROVIDER
#     llm = get_llm_provider(prov, **_provider_kwargs(prov))
#
#     # Load schema, hiring rules
#     resolver = SchemaResolverAgent()
#     eval_schema = resolver.get_evaluation_schema(position=payload.position)
#
#     retriever = KnowledgeRetrieverAgent()
#     rules = retriever.get_hiring_rules()
#
#     profile = cand.get("raw_profile", {})
#     if not profile:
#         profile = {
#             "full_name": cand.get("full_name"),
#             "email": cand.get("email"),
#             "phone": cand.get("phone"),
#             "tech_stack": cand.get("tech_stack"),
#             "years_experience": cand.get("years_experience"),
#             "japanese_level": cand.get("japanese_level"),
#             "project_experience": []
#         }
#
#     # Run evaluation agent
#     try:
#         eval_agent = EvaluationAgent(llm)
#         eval_res = eval_agent.evaluate(profile, payload.interviewer_note, eval_schema, rules)
#         if eval_res.get("_error") or eval_res.get("justification", "").startswith("Fallback values applied"):
#             raise RuntimeError(eval_res.get("justification"))
#     except Exception as e:
#         raise HTTPException(
#             status_code=503,
#             detail=f"Failed to evaluate candidate due to LLM Service failure: {str(e)}"
#         )
#
#     # Add candidate ID and position to evaluation result
#     eval_res["candidate_id"] = cand_id
#     eval_res["position"] = payload.position
#
#     # Persist via storage agent
#     storage = StorageAgent(db, CSV_PATH)
#     storage.save_candidate_evaluation(eval_res)
#
#     db.log_audit("api_evaluate", "EvaluationAgent", f"Completed manual interview evaluation for candidate {cand.get('full_name')} (ID: {cand_id}).")
#
#     return {
#         "candidate_id": cand_id,
#         "candidate_name": cand.get("full_name"),
#         "evaluation_result": eval_res,
#         "status": "completed"
#     }
#
# # --- New Candidate Edit/Delete APIs ---
#
# @app.put("/api/candidates/{cand_id}")
# def update_candidate(cand_id: str, profile: Dict[str, Any]):
#     """Updates candidate profile in DB."""
#     try:
#         db.save_candidate(cand_id, profile)
#         return {"message": f"Candidate {cand_id} updated successfully."}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
# @app.delete("/api/candidates/{cand_id}")
# def delete_candidate(cand_id: str):
#     """Deletes a candidate from SQLite."""
#     with db.get_connection() as conn:
#         cursor = conn.cursor()
#         cursor.execute("DELETE FROM candidates WHERE id = ?", (cand_id,))
#         cursor.execute("DELETE FROM evaluations WHERE candidate_id = ?", (cand_id,))
#         conn.commit()
#     return {"message": f"Candidate {cand_id} deleted."}
#
# @app.post("/api/candidates")
# def create_candidate_api(profile: Dict[str, Any]):
#     """Creates a new candidate profile in the DB."""
#     try:
#         cand_id = profile.get("id")
#         if not cand_id:
#             import uuid
#             name_val = profile.get("name", "") or profile.get("full_name", "")
#             if not isinstance(name_val, str):
#                 name_val = ""
#             name_slug = "".join([c for c in name_val if c.isalnum()]).lower()[:10]
#             cand_id = f"CAND-{name_slug or 'imported'}-{uuid.uuid4().hex[:4].upper()}"
#
#         db.save_candidate(cand_id, profile)
#         return {"message": "Candidate created successfully.", "candidate_id": cand_id}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
# # --- New Positions Management APIs ---
#
# @app.get("/api/positions")
# def list_positions_api():
#     """Returns list of positions."""
#     try:
#         return db.list_positions()
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
# class PositionPayload(BaseModel):
#     code: str
#     name: str
#
# @app.post("/api/positions")
# def add_position_api(payload: PositionPayload):
#     """Adds a new position."""
#     try:
#         db.add_position(payload.code, payload.name)
#         return {"message": f"Position {payload.code} added successfully."}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
# @app.delete("/api/positions/{code}")
# def delete_position_api(code: str):
#     """Deletes a position."""
#     try:
#         db.delete_position(code)
#         # Also clean up the schema JSON file if it exists
#         pos_clean = "".join([c for c in code.lower() if c.isalnum() or c in ("_", "-")]).strip()
#         path = f"knowledge/schemas/evaluation_form_{pos_clean}.json"
#         if os.path.exists(path):
#             os.remove(path)
#         return {"message": f"Position {code} deleted."}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
# # --- Employee Management APIs ---
#
# class HirePayload(BaseModel):
#     candidate_id: str
#     evaluation_id: Optional[int] = None
#     position: Optional[str] = None
#
# @app.get("/api/employees")
# def list_employees_api(include_dismissed: bool = False):
#     """Lists all active employees (or all including dismissed)."""
#     try:
#         return db.list_employees(include_dismissed=include_dismissed)
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
# @app.get("/api/employees/{emp_id}")
# def get_employee_api(emp_id: str):
#     """Retrieves a single employee profile."""
#     emp = db.get_employee(emp_id)
#     if not emp:
#         raise HTTPException(status_code=404, detail="Employee not found.")
#     return emp
#
# @app.post("/api/employees")
# def hire_employee_api(payload: HirePayload):
#     """Hires a candidate by mapping candidate + evaluation data to an employee record."""
#     import sqlite3 as _sqlite3
#
#     # Fetch candidate
#     cand = db.get_candidate(payload.candidate_id)
#     if not cand:
#         raise HTTPException(status_code=404, detail="Candidate not found.")
#
#     # Fetch evaluation if provided
#     eval_data: Dict[str, Any] = {}
#     if payload.evaluation_id:
#         with db.get_connection() as conn:
#             cursor = conn.cursor()
#             cursor.execute("SELECT * FROM evaluations WHERE id = ?", (payload.evaluation_id,))
#             row = cursor.fetchone()
#             if row:
#                 eval_data = dict(row)
#                 if eval_data.get("raw_evaluation_json"):
#                     try:
#                         raw_ev = json.loads(eval_data["raw_evaluation_json"])
#                         for k, v in raw_ev.items():
#                             if k not in eval_data:
#                                 eval_data[k] = v
#                     except Exception:
#                         pass
#
#     # Map candidate + evaluation → employee
#     emp_id = f"EMP-{uuid.uuid4().hex[:8].upper()}"
#     raw_profile = cand.get("raw_profile", {})
#
#     employee_data: Dict[str, Any] = {
#         "id": emp_id,
#         "candidate_id": payload.candidate_id,
#         "evaluation_id": payload.evaluation_id,
#         "full_name": cand.get("full_name", ""),
#         "email": cand.get("email", ""),
#         "phone": cand.get("phone", ""),
#         "position": payload.position or eval_data.get("position", ""),
#         "japanese_level": cand.get("japanese_level", ""),
#         "years_experience": cand.get("years_experience", 0.0),
#         "tech_stack": cand.get("tech_stack", []),
#         "hired_at": datetime.utcnow().isoformat(),
#         # Copy extra fields from candidate raw profile
#         **{k: v for k, v in raw_profile.items() if k not in ("id", "full_name", "email", "phone", "japanese_level", "years_experience", "tech_stack")},
#     }
#     # Merge extra evaluation fields that aren't already in the employee record
#     for k, v in eval_data.items():
#         if k not in ("id", "candidate_id", "created_at", "risk_points", "raw_evaluation_json") and k not in employee_data:
#             employee_data[k] = v
#
#     db.save_employee(emp_id, employee_data)
#     db.log_audit("api_hire", "EmployeeAPI", f"Hired candidate {cand.get('full_name')} (ID: {payload.candidate_id}) as employee {emp_id}.")
#
#     # Delete the evaluation record after successful hire
#     with db.get_connection() as conn:
#         cursor = conn.cursor()
#         if payload.evaluation_id:
#             cursor.execute("DELETE FROM evaluations WHERE id = ?", (payload.evaluation_id,))
#         else:
#             cursor.execute("DELETE FROM evaluations WHERE candidate_id = ?", (payload.candidate_id,))
#         conn.commit()
#
#     return {"employee_id": emp_id, "employee": db.get_employee(emp_id), "message": "Employee hired successfully."}
#
# @app.post("/api/employees/import")
# def import_employee_api(data: Dict[str, Any]):
#     """Imports or creates a new employee directly from a profile dictionary."""
#     try:
#         emp_id = data.get("id")
#         if not emp_id:
#             import uuid
#             name_val = data.get("full_name", "") or data.get("name", "")
#             if not isinstance(name_val, str):
#                 name_val = ""
#             name_slug = "".join([c for c in name_val if c.isalnum()]).lower()[:10]
#             emp_id = f"EMP-{name_slug or 'imported'}-{uuid.uuid4().hex[:4].upper()}"
#
#         # Ensure ID is saved properly
#         data["id"] = emp_id
#         db.save_employee(emp_id, data)
#         return {"message": "Employee imported successfully.", "employee_id": emp_id}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
# @app.put("/api/employees/{emp_id}")
# def update_employee_api(emp_id: str, data: Dict[str, Any]):
#     """Updates employee profile."""
#     try:
#         db.update_employee(emp_id, data)
#         return {"message": f"Employee {emp_id} updated successfully."}
#     except ValueError as e:
#         raise HTTPException(status_code=404, detail=str(e))
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
# @app.delete("/api/employees/{emp_id}")
# def dismiss_employee_api(emp_id: str):
#     """Soft-deletes (dismisses) an employee."""
#     emp = db.get_employee(emp_id)
#     if not emp:
#         raise HTTPException(status_code=404, detail="Employee not found.")
#     db.dismiss_employee(emp_id)
#     db.log_audit("api_dismiss", "EmployeeAPI", f"Employee {emp.get('full_name')} (ID: {emp_id}) dismissed.")
#     return {"message": f"Employee {emp_id} dismissed."}
#
# @app.get("/api/schemas/employee")
# def get_employee_schema_api():
#     """Retrieves Employee JSON schema."""
#     path = "knowledge/schemas/employee_profile.json"
#     try:
#         if os.path.exists(path):
#             with open(path, "r", encoding="utf-8") as f:
#                 return json.load(f)
#         # Return a minimal default schema if file doesn't exist
#         return {
#             "$schema": "http://json-schema.org/draft-07/schema#",
#             "title": "EmployeeProfile",
#             "type": "object",
#             "properties": {
#                 "full_name": {"type": "string", "description": "Full name of the employee"},
#                 "email": {"type": "string", "description": "Work email address"},
#                 "phone": {"type": "string", "description": "Phone number"},
#                 "position": {"type": "string", "description": "Job position / role"},
#                 "department": {"type": "string", "description": "Department or team"},
#                 "japanese_level": {"type": "string", "enum": ["N1","N2","N3","N4","N5","None"], "description": "JLPT level"},
#                 "years_experience": {"type": "number", "description": "Years of IT experience"},
#                 "tech_stack": {"type": "array", "items": {"type": "string"}, "description": "Core technologies"},
#                 "salary_grade": {"type": "string", "description": "Salary grade or band"},
#                 "start_date": {"type": "string", "description": "Employment start date (YYYY-MM-DD)"},
#                 "notes": {"type": "string", "description": "Internal HR notes"}
#             },
#             "required": ["full_name", "position"]
#         }
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
# @app.post("/api/schemas/employee")
# def save_employee_schema_api(schema: Dict[str, Any]):
#     """Saves Employee JSON schema."""
#     path = "knowledge/schemas/employee_profile.json"
#     try:
#         os.makedirs(os.path.dirname(path), exist_ok=True)
#         with open(path, "w", encoding="utf-8") as f:
#             json.dump(schema, f, indent=2)
#         return {"message": "Employee schema updated successfully."}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
#
# @app.post("/api/reset-data")
# def reset_data_api():
#     """Wipes all databases and upload directories."""
#     try:
#         # DB deletion
#         with db.get_connection() as conn:
#             cursor = conn.cursor()
#             for table in ["candidates", "evaluations", "runs", "audit_logs", "employees"]:
#                 cursor.execute(f"DELETE FROM {table}")
#             conn.commit()
#
#         # CSV deletion
#         if os.path.exists(CSV_PATH):
#             os.remove(CSV_PATH)
#
#         # Upload files deletion
#         if os.path.exists(RESUMES_DIR):
#             for f in os.listdir(RESUMES_DIR):
#                 fp = os.path.join(RESUMES_DIR, f)
#                 if os.path.isfile(fp):
#                     os.remove(fp)
#
#         db.log_audit("system", "ResetData", "Database and file storage reset triggered via API.")
#         return {"message": "All databases and upload files have been cleared successfully."}
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
# <<< PHASE 6

# ─── Hirec Automation Endpoints ──────────────────────────────────────────────

# >>> PHASE 6: form structure settings request models
# class FormStructureSaveRequest(BaseModel):
#     elements: List[Dict[str, Any]]
#     label: Optional[str] = None
#
# class ParseFormUrlRequest(BaseModel):
#     url: str
#     cookie_antiforgery: str = ""
#     cookie_idsrv: str = ""
#     cookie_idsrv_session: str = ""
# <<< PHASE 6

class HirecGenerateRequest(BaseModel):
    comment: str
    form_type: Optional[str] = "BA"
    # lang: Optional[str] = "vi"  # PHASE 6: multi-language output
    provider: Optional[str] = None

class HirecFillRequest(BaseModel):
    url: str
    comment: Optional[str] = ""
    cookie_antiforgery: str = ""
    cookie_idsrv: str = ""
    cookie_idsrv_session: str = ""
    form_type: Optional[str] = "BA"
    payload: Optional[Dict[str, Any]] = None  # structured form payload
    history_id: Optional[str] = None  # ID of pre-saved history entry to update

def _get_form_structure_path(form_type: str) -> str:
    ft = (form_type or "ba").lower()
    if ft not in ["ba", "pm", "se"]:
        ft = "ba"
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_dir, "data", "automation", f"form_structure_{ft}.json")

def _get_history_path() -> str:
    base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base_dir, "data", "automation", "run_history.json")

@app.get("/api/automation/form-structures")
def get_all_form_structures():
    """Returns all 3 form structures (BA, PM, SE)."""
    res = {}
    for ft in ["ba", "pm", "se"]:
        path = _get_form_structure_path(ft)
        if os.path.exists(path):
            with open(path, "r", encoding="utf-8") as f:
                res[ft.upper()] = json.load(f)
        else:
            res[ft.upper()] = {"form_type": ft.upper(), "elements": [], "updated_at": None}
    return res

# >>> PHASE 6: form structure settings (edit and parse from URL)
# @app.get("/api/automation/form-structures/{form_type}")
# def get_form_structure(form_type: str):
#     path = _get_form_structure_path(form_type)
#     if os.path.exists(path):
#         with open(path, "r", encoding="utf-8") as f:
#             return json.load(f)
#     return {"form_type": form_type.upper(), "elements": [], "updated_at": None}
#
# @app.put("/api/automation/form-structures/{form_type}")
# def save_form_structure(form_type: str, body: FormStructureSaveRequest):
#     path = _get_form_structure_path(form_type)
#     os.makedirs(os.path.dirname(path), exist_ok=True)
#     data = {
#         "form_type": form_type.upper(),
#         "label": body.label or f"{form_type.upper()} Form",
#         "updated_at": datetime.now().isoformat(),
#         "elements": body.elements,
#     }
#     with open(path, "w", encoding="utf-8") as f:
#         json.dump(data, f, indent=2, ensure_ascii=False)
#     db.log_audit("automation", "SaveFormStructure", f"Updated form structure for {form_type.upper()}")
#     return {"success": True, "data": data}
#
# @app.post("/api/automation/parse-form-url")
# def parse_form_url(payload: ParseFormUrlRequest):
#     """
#     Runs Playwright URL inspector (parse_form_url.js) to extract form structure from a live Hirec URL.
#     """
#     import subprocess
#     import json as _json
#
#     config = {
#         "url": payload.url,
#         "cookies": {
#             "antiforgery": payload.cookie_antiforgery,
#             "idsrv": payload.cookie_idsrv,
#             "idsrv_session": payload.cookie_idsrv_session,
#         }
#     }
#
#     files_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "files")
#     parser_script = os.path.join(files_dir, "parse_form_url.js")
#
#     if not os.path.exists(parser_script):
#         raise HTTPException(status_code=500, detail=f"parse_form_url.js not found at: {parser_script}")
#
#     run_env = {**os.environ}
#     local_browser_dir = os.path.join(files_dir, "node_modules", "playwright-core", ".local-browsers")
#     if os.environ.get("RENDER") or os.path.exists(local_browser_dir):
#         run_env["PLAYWRIGHT_BROWSERS_PATH"] = "0"
#     try:
#         result = subprocess.run(
#             ["node", parser_script],
#             input=_json.dumps(config),
#             capture_output=True,
#             text=True,
#             timeout=120,
#             cwd=files_dir,
#             env=run_env,
#         )
#
#         stdout = result.stdout.strip()
#         stderr = result.stderr.strip()
#
#         if stdout:
#             try:
#                 parsed = _json.loads(stdout)
#                 if stderr:
#                     parsed["logs"] = stderr
#                 return parsed
#             except _json.JSONDecodeError:
#                 return {"success": False, "error": "Invalid JSON output from parser script", "raw": stdout, "stderr": stderr}
#
#         return {"success": False, "error": f"Process exited with code {result.returncode}", "stderr": stderr}
#
#     except subprocess.TimeoutExpired:
#         raise HTTPException(status_code=408, detail="Form URL parsing timed out after 120 seconds.")
#     except Exception as e:
#         raise HTTPException(status_code=500, detail=str(e))
# <<< PHASE 6

@app.get("/api/automation/history")
def get_automation_history():
    path = _get_history_path()
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            try:
                return json.load(f)
            except Exception:
                return []
    return []

def _load_history() -> list:
    """Load history entries from JSON file."""
    path = _get_history_path()
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data if isinstance(data, list) else []
        except Exception:
            return []
    return []

def _save_history(entries: list):
    """Save history entries to JSON file (keeps last 50)."""
    path = _get_history_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    entries = entries[:50]
    # Replace in one step: a half-written file would read as empty and lose every payload
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(entries, f, indent=2, ensure_ascii=False)
    os.replace(path + ".tmp", path)

_history_lock = threading.RLock()

class SaveJsonRequest(BaseModel):
    form_type: Optional[str] = "BA"
    url: Optional[str] = ""
    payload: Dict[str, Any]
    comment: Optional[str] = ""

@app.post("/api/automation/save-json")
def save_json_to_history(body: SaveJsonRequest):
    """
    Saves a JSON payload to automation history BEFORE running automation.
    Returns a history_id that can be passed to hirec-fill to update status.
    This ensures the payload is preserved even if the automation run crashes.
    """
    history_id = str(uuid.uuid4())[:8]
    form_type = (body.form_type or "BA").upper()

    new_entry = {
        "id": history_id,
        "timestamp": datetime.now().isoformat(),
        "form_type": form_type,
        "url": body.url or "",
        "payload": body.payload,
        "status": "saved",
        "success": None,
        "message": "JSON saved, automation not run yet",
        "filled": 0,
        "errors": [],
        "logs": "",
        "comment": body.comment or "",
    }

    with _history_lock:
        history_entries = _load_history()
        history_entries.insert(0, new_entry)
        _save_history(history_entries)

    db.log_audit("automation", "SaveJSON", f"Pre-saved JSON payload (id={history_id}) for Form {form_type}")

    return {"success": True, "history_id": history_id}

class ValidateJsonRequest(BaseModel):
    form_type: Optional[str] = "BA"
    payload: Dict[str, Any]

@app.post("/api/automation/validate-json")
def validate_hirec_json(body: ValidateJsonRequest):
    """
    Validates a JSON payload against form structure keys and Hirec 20-character min-length rule.
    Enforces that ALL required form fields are present, have a non-empty value, and a reason >= 20 characters.
    """
    form_type = (body.form_type or "BA").upper()
    struct_path = _get_form_structure_path(form_type)
    elements = []
    if os.path.exists(struct_path):
        with open(struct_path, "r", encoding="utf-8") as f:
            elements = json.load(f).get("elements", [])

    errors = []
    payload = body.payload or {}

    expected_keys = set()
    radio_keys = set()
    textarea_keys = set()
    options_by_key = {}

    if elements:
        for el in elements:
            el_id = el.get("id", "")
            tag = el.get("tag", "").upper()
            if tag == "DIV" and (el_id.endswith("_choose") or el_id.endswith("__choose")):
                clean_k = el_id.replace("__choose", "").replace("_choose", "")
                expected_keys.add(clean_k)
                radio_keys.add(clean_k)
                options_by_key[clean_k] = el.get("childInputs", [])
            # Front PM renders Conclusion and Note as inputs, but they are still required
            elif el_id in ("Conclusion_", "Note_") or (tag == "TEXTAREA" and not el_id.endswith("_Reason")):
                clean_k = el_id.rstrip("_")
                expected_keys.add(clean_k)
                textarea_keys.add(clean_k)
    else:
        # Default expected keys for standard Hirec form if structure file is empty
        radio_keys = {
            "Japanese_Listening", "Japanese_Speaking", "Japanese_Writing", "Japanese_Reading",
            "English", "Academic background", "Educational level", "IT Experience", "Working experience in JP"
        }
        textarea_keys = {"Conclusion", "Note"}
        expected_keys = radio_keys | textarea_keys

    # Normalize payload keys (strip trailing underscore if present)
    normalized_payload = {}
    for k, v in (payload or {}).items():
        clean_k = k.rstrip("_") if (k.endswith("_") and not k.endswith("__")) else k
        normalized_payload[clean_k] = v
    payload = normalized_payload

    # 1. Check for missing required fields in JSON payload
    for k in sorted(expected_keys):
        if k not in payload:
            errors.append(f"Form {form_type} requires the field '{k}', which is missing from the payload.")

    # 2. Check each field provided in payload
    for key, val in payload.items():
        if isinstance(val, dict):
            v_val = str(val.get("value", "") or "").strip()
            reason = str(val.get("reason", "") or "").strip()

            if not v_val:
                errors.append(f"'{key}' has no value.")
            elif options_by_key.get(key) and not _match_option(v_val, options_by_key[key]):
                errors.append(f"'{key}': '{v_val}' is not one of the form's options.")

            if not reason:
                errors.append(f"'{key}' has no reason.")
            elif len(reason) < 20:
                errors.append(f"'{key}': the reason needs at least 20 characters (now {len(reason)}).")

        elif key in radio_keys:
            errors.append(f"'{key}' must be an object with 'value' and 'reason'.")

        elif isinstance(val, str):
            reason = val.strip()
            if key in ["Conclusion", "Note"] or key in textarea_keys:
                if not reason:
                    errors.append(f"'{key}' is empty.")
                elif len(reason) < 20:
                    errors.append(f"'{key}' needs at least 20 characters (now {len(reason)}).")

    return {
        "valid": len(errors) == 0,
        "errors": errors,
    }

def _match_option(value: str, options: List[str]) -> str:
    """
    Returns the form's exact spelling of an option, or "" if there is none.
    Some options hold double or trailing spaces that the LLM tends to tidy up,
    and the runner can only click an exact match.
    """
    wanted = "".join(str(value).split()).lower()
    return next((o for o in options if "".join(o.split()).lower() == wanted), "")

@app.post("/api/automation/hirec-generate")
def hirec_generate_payload(payload: HirecGenerateRequest):
    """
    Calls system LLM to generate structured Hirec form payload
    based on the loaded form structure for `form_type` (BA, PM, SE).
    Includes information sufficiency classifier (detects missing fields without hallucinating),
    enforces >= 20 characters per text/reason field,
    and always writes the feedback in Vietnamese.
    """
    from app.config import DEFAULT_PROVIDER
    provider_name = payload.provider or DEFAULT_PROVIDER
    kwargs = _provider_kwargs(provider_name)
    llm = get_llm_provider(provider_name, **kwargs)

    form_type = (payload.form_type or "BA").upper()
    target_lang_name = "VIETNAMESE (Tiếng Việt)"  # the UI is English, the Hirec feedback is not

    struct_path = _get_form_structure_path(form_type)
    elements = []
    if os.path.exists(struct_path):
        with open(struct_path, "r", encoding="utf-8") as f:
            data = json.load(f)
            elements = data.get("elements", [])

    schema_fields = {}
    valid_options_str = []
    field_options = {}
    for el in elements:
        tag = el.get("tag", "").upper()
        el_id = el.get("id", "")
        child_inputs = el.get("childInputs", [])

        if tag == "DIV" and (el_id.endswith("_choose") or el_id.endswith("__choose")):
            key_name = el_id.replace("__choose", "").replace("_choose", "")
            schema_fields[key_name] = {"value": "<one of valid options or empty if missing>", "reason": f"<detailed explanation in {target_lang_name} at least 25 chars>"}
            valid_options_str.append(f"- {key_name}: options = {json.dumps(child_inputs)}")
            field_options[key_name] = child_inputs
        elif tag == "TEXTAREA" and not el_id.endswith("_Reason") and not el_id.endswith("__Reason"):
            key_name = el_id.rstrip("_")
            schema_fields[key_name] = f"<detailed summary text in {target_lang_name} at least 25 chars>"
        elif tag == "INPUT":
            schema_fields[el_id] = "<string input>"

    if not schema_fields:
        schema_fields = {
            "Japanese_Listening": {"value": "N2", "reason": "Nghe hiểu tốt các cuộc trao đổi công việc hằng ngày."},
            "Japanese_Speaking": {"value": "N2", "reason": "Nói trôi chảy và phản xạ nhanh khi trao đổi kỹ thuật."},
            "Conclusion": "Năng lực chuyên môn tốt, đáp ứng yêu cầu của dự án.",
            "Note": "Đề xuất chuyển ứng viên sang vòng phỏng vấn tiếp theo."
        }

    system_prompt = f"""You are an expert HR interviewer assistant for a Japanese IT outsourcing company.
Your task is to parse an interviewer's free-text feedback about a candidate for a {form_type} role and generate a structured JSON payload for the Hirec feedback form.

CRITICAL RULES:
1. LANGUAGE RULE (MANDATORY):
   - All reasons, explanations, conclusions, notes, and free-text inputs MUST be written in {target_lang_name}, whatever language the feedback is in.
   - Keep technical terms and proper nouns as they are. NEVER translate the "value" of a rating: copy it exactly from VALID OPTIONS.
2. DO NOT HALLUCINATE OR INVENT INFORMATION.
   - If the feedback text DOES NOT contain sufficient information to assess a criteria/rating, set "value": "" and "reason": "" for that criteria, and include the field name in "missing_fields". DO NOT write filler sentences explaining missing information in "reason".
3. 20-CHARACTER LENGTH RULE FOR HIREC:
   - Hirec requires EVERY provided reason string, explanation, conclusion, and note to be AT LEAST 20 CHARACTERS long.
   - For criteria where information IS available, "reason" MUST be detailed sentences in {target_lang_name} with AT LEAST 25 CHARACTERS.
4. OUTPUT FORMAT:
   Return ONLY a valid JSON object matching this structure:
   {{
     "payload": {{
        {json.dumps(schema_fields, indent=2)}
     }},
     "missing_fields": ["<list of criteria names where feedback lacked information>"],
     "is_sufficient": true_or_false
   }}

VALID OPTIONS for fields:
{chr(10).join(valid_options_str) if valid_options_str else "Choose appropriate ratings."}"""

    user_prompt = f"""Interviewer's feedback for {form_type} candidate:

{payload.comment}

Generate full Hirec form payload JSON."""

    try:
        raw = llm.generate(user_prompt, system_prompt=system_prompt, json_mode=True)
        raw = raw.strip()
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        raw = raw.strip()

        parsed = json.loads(raw)
        
        # Support both wrapped format {payload, missing_fields} or direct payload object
        final_payload = parsed.get("payload", parsed)
        missing_fields = parsed.get("missing_fields", [])

        # Post-process validation & missing fields detector
        short_reason_fields = []
        for k, v in final_payload.items():
            if isinstance(v, dict):
                val = v.get("value", "")
                if val and field_options.get(k):
                    val = v["value"] = _match_option(val, field_options[k])
                reason = v.get("reason", "")
                if not val:
                    v["reason"] = ""  # Keep reason empty if value is missing/not provided
                    if k not in missing_fields:
                        missing_fields.append(k)
                elif reason and len(reason.strip()) < 20:
                    short_reason_fields.append(k)
            elif isinstance(v, str) and k in ["Conclusion", "Note"] and len(v.strip()) < 20:
                short_reason_fields.append(k)

        return {
            "success": True,
            "payload": final_payload,
            "missing_fields": list(set(missing_fields)),
            "short_reason_fields": short_reason_fields,
            "is_sufficient": len(missing_fields) == 0,
        }

    except json.JSONDecodeError as e:
        return {"success": False, "error": f"LLM returned invalid JSON: {str(e)}", "raw": raw}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


RUN_TIMEOUT_SECONDS = 180

def _run_automation(payload: HirecFillRequest, events: queue.Queue):
    """
    Runs the Node runner and records the outcome in history.
    It has its own thread, so closing the browser tab neither stops the run nor loses its result.
    """
    form_type = (payload.form_type or "BA").upper()
    data = payload.payload or {}
    config = {
        "url": payload.url,
        "form_type": form_type,
        "payload": data,
        "cookies": {
            "antiforgery": payload.cookie_antiforgery,
            "idsrv": payload.cookie_idsrv,
            "idsrv_session": payload.cookie_idsrv_session,
        }
    }
    files_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "files")
    run_env = {**os.environ}
    local_browser_dir = os.path.join(files_dir, "node_modules", "playwright-core", ".local-browsers")
    if os.environ.get("RENDER") or os.path.exists(local_browser_dir):
        run_env["PLAYWRIGHT_BROWSERS_PATH"] = "0"

    logs: List[str] = []
    seen = {"filled": 0, "total": 0, "errors": []}  # what is known if the runner dies mid-way
    result: Dict[str, Any] = {}
    timed_out = threading.Event()
    watchdog = None

    def stopped(reason: str) -> Dict[str, Any]:
        progress = f" after filling {seen['filled']} of {seen['total']} fields" if seen["total"] else ""
        return {
            "success": False,
            "error": f"{reason}{progress}. Check the draft on Hirec: it may not have been saved.",
            "filled": seen["filled"],
            "errors": seen["errors"],
        }

    try:
        proc = subprocess.Popen(
            ["node", os.path.join(files_dir, "hirec_runner.js")],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, encoding="utf-8", errors="replace", bufsize=1, cwd=files_dir, env=run_env,
        )

        def kill():
            timed_out.set()
            proc.kill()

        watchdog = threading.Timer(RUN_TIMEOUT_SECONDS, kill)
        watchdog.start()
        proc.stdin.write(json.dumps(config))
        proc.stdin.close()

        for line in proc.stderr:
            line = line.rstrip("\r\n")
            if not line:
                continue
            if not line.startswith("[PROGRESS]"):
                logs.append(line)
                continue
            try:
                event = json.loads(line[len("[PROGRESS]"):])
            except json.JSONDecodeError:
                continue
            seen["total"] = event.get("total", seen["total"])
            seen["filled"] = event.get("filled", seen["filled"])
            if event.get("status") == "error":
                seen["errors"].append({"field": event.get("field"), "error": event.get("error")})
            events.put(event)

        output = proc.stdout.read().strip()
        proc.wait()

        if timed_out.is_set():
            result = stopped(f"Stopped: the run took more than {RUN_TIMEOUT_SECONDS} seconds")
        else:
            try:
                result = json.loads(output)
            except json.JSONDecodeError:
                detail = logs[-1] if logs else f"exit code {proc.returncode}"
                result = stopped(f"The automation crashed ({detail})")
    except FileNotFoundError:
        result = {"success": False, "error": "Node.js is not installed on the server ('node' not found)."}
    except Exception as e:
        result = stopped(f"The server failed while running the automation ({e})")
    finally:
        if watchdog:
            watchdog.cancel()
        result["logs"] = "\n".join(logs)
        try:
            _update_or_create_history(
                payload.history_id, form_type, payload.url, data,
                status="success" if result.get("success") else "failed",
                success=bool(result.get("success")),
                message=result.get("message") or result.get("error"),
                filled=result.get("filled", 0),
                errors=result.get("errors", []),
                logs=result["logs"],
            )
        except Exception as e:
            result["message"] = f"{result.get('message') or result.get('error')} (Run history could not be updated: {e})"
        events.put({"type": "done", "result": result})

def _start_run(payload: HirecFillRequest) -> queue.Queue:
    form_type = (payload.form_type or "BA").upper()
    payload.history_id = payload.history_id or str(uuid.uuid4())[:8]
    # Recorded before the run starts, so the JSON can be rerun whatever happens next
    _update_or_create_history(
        payload.history_id, form_type, payload.url, payload.payload or {},
        status="running", success=False, message="Running...",
    )
    db.log_audit("automation", "HirecFillRequest", f"Form: {form_type}, URL: {payload.url}, history: {payload.history_id}")
    events: queue.Queue = queue.Queue()
    threading.Thread(target=_run_automation, args=(payload, events), daemon=True).start()
    return events

@app.post("/api/automation/hirec-fill")
def hirec_fill_form(payload: HirecFillRequest):
    """Runs the Hirec form automation and returns the final result."""
    events = _start_run(payload)
    while True:
        event = events.get()
        if event["type"] == "done":
            return event["result"]

@app.post("/api/automation/hirec-fill-stream")
def hirec_fill_stream(payload: HirecFillRequest):
    """SSE version of hirec-fill: streams progress events, then a final 'done' event."""
    events = _start_run(payload)

    def event_stream():
        while True:
            event = events.get()
            yield f"data: {json.dumps(event)}\n\n"
            if event["type"] == "done":
                return

    return StreamingResponse(event_stream(), media_type="text/event-stream")

def _update_or_create_history(
    history_id: str | None,
    form_type: str,
    url: str,
    payload: dict,
    status: str = "error",
    success: bool = False,
    message: str | None = None,
    filled: int = 0,
    errors: list | None = None,
    logs: str = "",
):
    """Update existing history entry by id, or create new one if id not found."""
    with _history_lock:
        _write_history_entry(history_id, form_type, url, payload, status, success, message, filled, errors, logs)

def _write_history_entry(history_id, form_type, url, payload, status, success, message, filled, errors, logs):
    history_entries = _load_history()

    update_fields = {
        "status": status,
        "success": success,
        "message": message,
        "filled": filled,
        "errors": errors or [],
        "logs": logs,
        "ran_at": datetime.now().isoformat(),
    }

    if history_id:
        # Find and update existing entry
        found = False
        for entry in history_entries:
            if entry.get("id") == history_id:
                entry.update(update_fields)
                found = True
                break
        if not found:
            # Fallback: create new entry with the given id
            new_item = {
                "id": history_id,
                "timestamp": datetime.now().isoformat(),
                "form_type": form_type,
                "url": url,
                "payload": payload,
                **update_fields,
            }
            history_entries.insert(0, new_item)
    else:
        # No pre-saved id — create new entry (backward compat)
        new_item = {
            "id": str(uuid.uuid4())[:8],
            "timestamp": datetime.now().isoformat(),
            "form_type": form_type,
            "url": url,
            "payload": payload,
            **update_fields,
        }
        history_entries.insert(0, new_item)

    _save_history(history_entries)

def _close_interrupted_runs():
    """A run cannot outlive the server, so anything still 'running' at startup was cut off."""
    with _history_lock:
        entries = _load_history()
        stale = [e for e in entries if e.get("status") == "running"]
        for entry in stale:
            entry.update(status="failed", message="The server stopped during this run. Check the draft on Hirec.")
        if stale:
            _save_history(entries)

_close_interrupted_runs()

# App initialization logs
db.log_audit("system", "Startup", "FastAPI Service initialized.")

