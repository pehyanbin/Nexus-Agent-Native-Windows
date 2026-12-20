import ast, math, operator, asyncio, inspect
from dataclasses import dataclass
from jsonschema import validate, ValidationError
from .storage import memories, save, uid
from .files import files
from .terminal import terminal
from .research import research


@dataclass
class Tool:
    name: str
    description: str
    parameters: dict
    group: str
    permission: str
    risk: str
    handler: object
    timeout: int

    def spec(self):
        return dict(
            type="function",
            function=dict(
                name=self.name, description=self.description, parameters=self.parameters
            ),
        )

    def public(self):
        return dict(
            **self.spec()["function"],
            group=self.group,
            permission=self.permission,
            risk=self.risk,
            timeout=self.timeout
        )

    def check(self, args):
        try:
            validate(args, self.parameters)
        except ValidationError as e:
            raise ValueError("Invalid arguments: " + e.message[:200]) from None

    async def run(self, t, args, output):
        self.check(args)
        async with asyncio.timeout(self.timeout):
            if inspect.iscoroutinefunction(self.handler):
                return await self.handler(t, output, **args)
            if self.group == "Files" and self.permission == "read":
                return await asyncio.to_thread(self.handler, t, output, **args)
            return self.handler(t, output, **args)


registry = {}


def register(name, desc, group, fields, handler, permission="read", timeout=30):
    props = {}
    required = []
    for field in fields.split():
        k = field.rstrip("?")
        if k == field:
            required.append(k)
        props[k] = dict(
            type="string",
            maxLength=100000 if k == "content" else 4096,
            minLength=0 if k == "content" else 1,
        )
        if k == "shell":
            props[k] = dict(type="string", enum=["auto", "cmd", "powershell", "sh", "bash"])
        if k == "seq":
            props[k] = dict(type="integer", minimum=1)
        if k == "timeout":
            props[k] = dict(type="integer", minimum=1, maximum=120)
        if k == "steps":
            props[k] = dict(
                type="array",
                minItems=1,
                maxItems=12,
                items=dict(type="string", maxLength=160),
            )
    schema = dict(
        type="object", properties=props, required=required, additionalProperties=False
    )
    if name in registry:
        raise ValueError("Duplicate tool")
    registry[name] = Tool(
        name,
        desc,
        schema,
        group,
        permission,
        {
            "read": "low",
            "writes": "medium",
            "memory": "medium",
            "terminal": "high",
            "research": "external",
        }[permission],
        handler,
        timeout,
    )


for name, fields in dict(
    list_directory="path?",
    read_file="path",
    create_file="path content",
    write_file="path content",
    edit_file="path old content",
    append_file="path content",
    delete_file="path",
    rename_file="path destination",
    move_file="path destination",
    copy_file="path destination",
    create_directory="path",
    search_files="query path?",
    search_file_content="query path?",
    get_file_info="path",
    generate_diff="path content? seq?",
    restore_file="path seq",
).items():

    def handler(t, out, _op=name, **kw):
        return files(t["project"], _op, **kw)

    register(
        name,
        name.replace("_", " ").capitalize()
        + " within the project. Use relative paths. "
        + (
            "Replace one unique old string with content." if name == "edit_file" else ""
        ),
        "Files",
        fields,
        handler,
        (
            "read"
            if name.startswith(("list", "read", "search", "get", "generate"))
            else "writes"
        ),
    )


def calculate(t, out, expression):
    ops = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
        ast.FloorDiv: operator.floordiv,
    }

    def evaluate(n):
        if isinstance(n, ast.Constant) and type(n.value) in (float, int):
            v = n.value
        elif isinstance(n, ast.UnaryOp) and isinstance(n.op, (ast.USub, ast.UAdd)):
            v = (-1 if isinstance(n.op, ast.USub) else 1) * evaluate(n.operand)
        elif isinstance(n, ast.BinOp) and type(n.op) in ops:
            x, y = evaluate(n.left), evaluate(n.right)
            if isinstance(n.op, ast.Pow) and abs(y) > 100:
                raise ValueError("Exponent limit")
            v = ops[type(n.op)](x, y)
        else:
            raise ValueError("Use arithmetic only")
        if isinstance(v, complex) or abs(v) > 1e100 or not math.isfinite(v):
            raise ValueError("Number out of range")
        return v

    if len(expression) > 500:
        raise ValueError("Expression too long")
    return {"result": evaluate(ast.parse(expression, mode="eval").body)}


register(
    "calculate",
    "Evaluate arithmetic using + - * / % ** and parentheses",
    "Calculator",
    "expression",
    calculate,
)


async def shell(t, out, **kw):
    return await terminal(t["project"], output=out, **kw)


async def web(t, out, **kw):
    return await research(**kw)


register(
    "run_command",
    "On Windows, approved exact diagnostics nvidia-smi, ver, dir, Get-Location and Get-ChildItem run natively regardless of shell selection. Other commands run in a disposable offline Docker container. Shell auto follows Docker engine OS; choose cmd or powershell for Windows, sh or bash for Linux. Changes commit on exit 0.",
    "Terminal",
    "command cwd? timeout? shell?",
    shell,
    "terminal",
    140,
)
register("web_search", "Search DuckDuckGo Lite", "Research", "query", web, "research")
register(
    "read_webpage",
    "Read a public HTTP or HTTPS page",
    "Research",
    "url",
    web,
    "research",
)


def plan(t, out, steps):
    t["plan"] = steps
    return dict(steps=steps)


register(
    "set_plan",
    "Set or update the short task checklist. Prefix finished steps with [x].",
    "Tasks",
    "steps",
    plan,
)
register(
    "recall_memory",
    "List approved project memories",
    "Memory",
    "",
    lambda t, out: dict(memories=memories(t["project"])),
)
register(
    "save_memory",
    "Remember a user preference or fact for this project",
    "Memory",
    "content",
    lambda t, out, content: save(
        "memory", dict(id=uid(), project=t["project"], content=content)
    ),
    "memory",
)
