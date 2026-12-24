import json
from flask import Flask, render_template, request, jsonify
from ANALIZADOR import (
    lexer,
    Parser,
    SemanticAnalyzer,
    ASTNode,
    Block,
    Assign,
    Print,
    If,
    While,
    BinOp,
    Literal,
    Variable,
)

app = Flask(__name__)


# --- GENERADOR DE CÓDIGO DESTINO (AST -> JAVASCRIPT) ---
class CodeGenerator:
    def __init__(self):
        self.declaradas: set[str] = set()

    def gen(self, node: ASTNode, indent: int = 0) -> str:
        pad = "    " * indent

        if isinstance(node, Block):
            return "\n".join(self.gen(stmt, indent) for stmt in node.statements)

        elif isinstance(node, Assign):
            val = self.gen(node.value)
            if node.name not in self.declaradas:
                self.declaradas.add(node.name)
                return f"{pad}let {node.name} = {val};"
            return f"{pad}{node.name} = {val};"

        elif isinstance(node, Print):
            return f"{pad}console.log({self.gen(node.expression)});"

        elif isinstance(node, If):
            cond = self.gen(node.condition)
            then_code = self.gen(node.then_block, indent + 1)
            code = f"{pad}if ({cond}) {{\n{then_code}\n{pad}}}"
            if node.else_block:
                else_code = self.gen(node.else_block, indent + 1)
                code += f" else {{\n{else_code}\n{pad}}}"
            return code

        elif isinstance(node, While):
            cond = self.gen(node.condition)
            body_code = self.gen(node.body, indent + 1)
            return f"{pad}while ({cond}) {{\n{body_code}\n{pad}}}"

        elif isinstance(node, BinOp):
            left = self.gen(node.left)
            right = self.gen(node.right)
            if node.op == "=":
                return f"({left} === {right})"
            if node.op == "\\":
                return f"Math.trunc({left} / {right})"
            return f"({left} {node.op} {right})"

        elif isinstance(node, Literal):
            return json.dumps(node.value, ensure_ascii=False)

        elif isinstance(node, Variable):
            return node.name

        return ""


# --- SERIALIZADOR DEL ÁRBOL SINTÁCTICO ABSTRACTO ---
def ast_to_dict(node: ASTNode | None):
    if node is None:
        return None
    resultado = {"nodo": type(node).__name__}
    for clave, valor in node.__dict__.items():
        if isinstance(valor, ASTNode):
            resultado[clave] = ast_to_dict(valor)
        elif isinstance(valor, list):
            resultado[clave] = [ast_to_dict(item) for item in valor]
        else:
            resultado[clave] = valor
    return resultado


# --- INTÉRPRETE PARA EJECUTAR EL AST DE TU ANALIZADOR ---
class Interpreter:
    def __init__(self):
        self.env = {}
        self.output = []

    def eval_node(self, node):
        if isinstance(node, Block):
            for stmt in node.statements:
                self.eval_node(stmt)

        elif isinstance(node, Assign):
            val = self.eval_node(node.value)
            self.env[node.name] = val

        elif isinstance(node, Print):
            val = self.eval_node(node.expression)
            self.output.append(str(val))

        elif isinstance(node, If):
            if self.eval_node(node.condition):
                self.eval_node(node.then_block)
            elif node.else_block:
                self.eval_node(node.else_block)

        elif isinstance(node, While):
            iteraciones = 0
            while self.eval_node(node.condition):
                self.eval_node(node.body)
                iteraciones += 1
                if iteraciones > 1000:
                    raise RuntimeError("Bucle infinito detenido (más de 1000 iteraciones).")

        elif isinstance(node, Literal):
            return node.value

        elif isinstance(node, Variable):
            return self.env[node.name]

        elif isinstance(node, BinOp):
            left = self.eval_node(node.left)
            right = self.eval_node(node.right)
            op = node.op
            if op == "+":
                return left + right
            elif op == "-":
                return left - right
            elif op == "*":
                return left * right
            elif op == "/":
                return left / right
            elif op == "\\":
                return left // right
            elif op == ">":
                return left > right
            elif op == "<":
                return left < right
            elif op == "=":
                return left == right

    def run(self, ast):
        self.eval_node(ast)
        return self.output


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/compilar", methods=["POST"])
def compilar():
    data = request.get_json()
    codigo = data.get("codigo", "")

    if not codigo.strip():
        return jsonify({
            "exito": False,
            "mensajes": ["⚠️ El editor está vacío. Escribe alguna instrucción para compilar."],
            "tokens": [],
            "ast": None,
            "variables": {},
            "codigo_compilado": "",
        })

    tokens_serializados = []
    ast_serializado = None

    try:
        # 1. Fase Léxica
        tokens = lexer(codigo)
        tokens_serializados = [
            t._asdict() for t in tokens if t.tipo != "FIN_ACCION"
        ]

        # 2. Fase Sintáctica
        ast = Parser(tokens).parse()
        ast_serializado = ast_to_dict(ast)

        # 3. Fase Semántica
        SemanticAnalyzer().visit(ast)

        # 4. Generación de Código Destino (Compilación a JS)
        codigo_compilado = CodeGenerator().gen(ast)

        # 5. Ejecución del AST para obtener salida y memoria
        interprete = Interpreter()
        salidas = interprete.run(ast)

        mensajes = [
            "🎉 ¡Felicidades! Escribiste el código de forma correcta utilizando las variables, tipos y operadores válidos."
        ]

        if salidas:
            resultado_texto = "\n".join(salidas)
            mensajes.append(
                f"🎊 Enhorabuena, imprimiste en pantalla con la estructura correcta:\n\n> {resultado_texto}"
            )
        else:
            mensajes.append(
                f"✅ Compilación exitosa ({len(ast.statements)} sentencias analizadas sin errores)."
            )

        return jsonify({
            "exito": True,
            "mensajes": mensajes,
            "tokens": tokens_serializados,
            "ast": ast_serializado,
            "variables": interprete.env,
            "codigo_compilado": codigo_compilado,
        })

    except (SyntaxError, NameError, RuntimeError, Exception) as e:
        return jsonify({
            "exito": False,
            "mensajes": [f"❌ Error durante la compilación:\n{str(e)}"],
            "tokens": tokens_serializados,
            "ast": ast_serializado,
            "variables": {},
            "codigo_compilado": "",
        })


if __name__ == "__main__":
    print("Servidor corriendo en http://127.0.0.1:5000")
    app.run(debug=True, port=5000)