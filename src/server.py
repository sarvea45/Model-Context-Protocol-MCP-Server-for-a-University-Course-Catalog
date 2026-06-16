import json
from contextlib import asynccontextmanager
from typing import Optional, List
import networkx as nx
from pydantic import AnyUrl

from fastapi import FastAPI, Request
from starlette.responses import Response
from starlette.routing import Mount

import mcp.types as types
from mcp.server import Server
from mcp.server.sse import SseServerTransport

from sqlalchemy.orm import Session
from .database import SessionLocal, engine
from .models import Department, Instructor, Course, Prerequisite

mcp_server = Server("course-catalog-server")

@mcp_server.list_tools()
async def handle_list_tools() -> list[types.Tool]:
    return [
        types.Tool(
            name="search_courses",
            description="Searches the university course catalog for courses matching a query string. Can be filtered by a specific department code.",
            inputSchema={
                "type": "object",
                "properties": {
                    "query": {"type": "string"},
                    "department_code": {"type": "string"}
                },
                "required": ["query"]
            }
        ),
        types.Tool(
            name="get_prerequisites",
            description="Retrieves the direct prerequisites for a given course code.",
            inputSchema={
                "type": "object",
                "properties": {
                    "course_code": {"type": "string"}
                },
                "required": ["course_code"]
            }
        ),
        types.Tool(
            name="lookup_instructor",
            description="Finds an instructor's details by their name.",
            inputSchema={
                "type": "object",
                "properties": {
                    "instructor_name": {"type": "string"}
                },
                "required": ["instructor_name"]
            }
        ),
        types.Tool(
            name="get_prerequisite_graph",
            description="Returns the full dependency graph for a course.",
            inputSchema={
                "type": "object",
                "properties": {
                    "course_code": {"type": "string"}
                },
                "required": ["course_code"]
            }
        )
    ]

@mcp_server.call_tool()
async def handle_call_tool(name: str, arguments: dict | None) -> list[types.TextContent]:
    arguments = arguments or {}
    db = SessionLocal()
    try:
        if name == "search_courses":
            query = arguments.get("query", "")
            dept_code = arguments.get("department_code")
            q = db.query(Course)
            if query:
                q = q.filter(Course.title.ilike(f"%{query}%") | Course.description.ilike(f"%{query}%"))
            if dept_code:
                q = q.join(Department).filter(Department.code.ilike(dept_code))
            courses = q.all()
            res = [{"course_code": c.course_code, "title": c.title, "credits": c.credits} for c in courses]
            return [types.TextContent(type="text", text=json.dumps(res))]
            
        elif name == "get_prerequisites":
            c_code = arguments.get("course_code")
            course = db.query(Course).filter(Course.course_code.ilike(c_code)).first()
            if not course:
                return [types.TextContent(type="text", text=json.dumps({"course_code": c_code, "prerequisites": []}))]
            prereqs = [{"course_code": p.course_code, "title": p.title} for p in course.prerequisites]
            res = {"course_code": course.course_code, "prerequisites": prereqs}
            return [types.TextContent(type="text", text=json.dumps(res))]

        elif name == "lookup_instructor":
            i_name = arguments.get("instructor_name")
            instructor = db.query(Instructor).filter(Instructor.name.ilike(f"%{i_name}%")).first()
            if not instructor:
                return [types.TextContent(type="text", text=json.dumps({"error": "Instructor not found"}))]
            res = {
                "name": instructor.name,
                "email": instructor.email,
                "department_name": instructor.department.name if instructor.department else ""
            }
            return [types.TextContent(type="text", text=json.dumps(res))]

        elif name == "get_prerequisite_graph":
            c_code = arguments.get("course_code")
            G = nx.DiGraph()
            all_courses = db.query(Course).all()
            for c in all_courses:
                G.add_node(c.course_code)
                for p in c.prerequisites:
                    # p is a prerequisite for c
                    G.add_edge(p.course_code, c.course_code)
            
            target = db.query(Course).filter(Course.course_code.ilike(c_code)).first()
            if not target:
                return [types.TextContent(type="text", text=json.dumps({"nodes": [], "edges": []}))]
            
            try:
                ancestors = nx.ancestors(G, target.course_code)
            except nx.NetworkXError:
                ancestors = set()
            
            nodes_to_include = ancestors | {target.course_code}
            subgraph = G.subgraph(nodes_to_include)
            
            nodes = [{"id": n} for n in subgraph.nodes]
            edges = [{"source": u, "target": v} for u, v in subgraph.edges]
            res = {"nodes": nodes, "edges": edges}
            return [types.TextContent(type="text", text=json.dumps(res))]
            
        else:
            raise ValueError(f"Unknown tool: {name}")
    finally:
        db.close()

@mcp_server.list_resources()
async def handle_list_resources() -> list[types.Resource]:
    return [
        types.Resource(
            uri=AnyUrl("course-catalog://course_descriptions"),
            name="course_descriptions",
            mimeType="text/plain",
            description="A formatted list of all courses and their descriptions"
        ),
        types.Resource(
            uri=AnyUrl("course-catalog://department_directory"),
            name="department_directory",
            mimeType="text/plain",
            description="A formatted list of all departments and their codes"
        )
    ]

@mcp_server.read_resource()
async def handle_read_resource(uri: AnyUrl) -> str:
    uri_str = str(uri)
    db = SessionLocal()
    try:
        if uri_str == "course-catalog://course_descriptions" or uri_str == "course-catalog://course_descriptions/":
            courses = db.query(Course).all()
            lines = [f"[{c.course_code}] {c.title}: {c.description}" for c in courses]
            return "\n".join(lines)
        elif uri_str == "course-catalog://department_directory" or uri_str == "course-catalog://department_directory/":
            depts = db.query(Department).all()
            lines = [f"{d.name} ({d.code})" for d in depts]
            return "\n".join(lines)
        else:
            raise ValueError(f"Unknown resource: {uri_str}")
    finally:
        db.close()

@mcp_server.list_prompts()
async def handle_list_prompts() -> list[types.Prompt]:
    return [
        types.Prompt(
            name="course_comparison_template",
            description="Template for comparing two courses",
            arguments=[
                types.PromptArgument(name="course_code_1", description="First course code", required=True),
                types.PromptArgument(name="course_code_2", description="Second course code", required=True)
            ]
        )
    ]

@mcp_server.get_prompt()
async def handle_get_prompt(name: str, arguments: dict | None) -> types.GetPromptResult:
    arguments = arguments or {}
    if name == "course_comparison_template":
        c1 = arguments.get("course_code_1", "{{course_code_1}}")
        c2 = arguments.get("course_code_2", "{{course_code_2}}")
        text = f"Create a table comparing the following two courses: {c1} and {c2}. Include columns for Title, Credits, Description, and Prerequisites."
        return types.GetPromptResult(
            description="Template for comparing two courses",
            messages=[
                types.PromptMessage(
                    role="user",
                    content=types.TextContent(
                        type="text",
                        text=text
                    )
                )
            ]
        )
    raise ValueError(f"Unknown prompt: {name}")

app = FastAPI()

sse = SseServerTransport("/messages")

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/sse")
async def handle_sse(request: Request):
    async with sse.connect_sse(
        request.scope, request.receive, request._send
    ) as streams:
        await mcp_server.run(
            streams[0], streams[1], mcp_server.create_initialization_options()
        )
    return Response()

app.mount("/messages", sse.handle_post_message)
