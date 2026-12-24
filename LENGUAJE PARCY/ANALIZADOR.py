import re
from typing import NamedTuple


class Token(NamedTuple):
    tipo: str
    valor: str
    linea: int


ESPECIFICACION_TOKENS = [
    ("ARCHIVO_X",     r"[a-zA-Z0-9_]+\.x"),
    ("RET",           r"~ret\b"),
    ("IMP",           r"~imp\b"),
    ("ESC",           r"~esc\b"),
    ("TIPO",          r"<(?:E|D|S|C|V)>"),
    ("ABRE_BLOQUE",   r"->"),
    ("CIERRA_BLOQUE", r"<-"),
    ("DECIMAL",       r"\d+\.\d+"),
    ("ENTERO",        r"\d+"),
    ("CADENA",        r'"[^"]*"'),
    ("CARACTER",      r"'[^']'"),
    ("RESERVADA",     r"\b(?:use|si|mientras)\b"),
    ("ID_FUNCION",    r"[A-Z][A-Z0-9_]*"),
    ("ID_VAR",        r"[a-z][a-z0-9_]*"),
    ("ASIG",          r":"),
    ("PIPE",          r"\|"),
    ("CARET",         r"\^"),
    ("COMA",          r","),
    ("PUNTO_COMA",    r";"),
    ("PUNTO",         r"\."),
    ("PAREN_IZQ",     r"\("),
    ("PAREN_DER",     r"\)"),
    ("LLAVE_IZQ",     r"\{"),
    ("LLAVE_DER",     r"\}"),
    ("CORCHETE_IZQ",  r"\["),
    ("CORCHETE_DER",  r"\]"),
    ("OP_ARIT",       r"[+\-*/\\]"),
    ("OP_REL",        r"[><=]"),
    ("OP_LOG",        r"&"),
    ("NEGACION",      r"!"),
    ("FIN_ACCION",    r"\n"),
    ("ESPACIO",       r"[ \t\r]+"),
    ("ERROR",         r"."),
]


def lexer(codigo_fuente: str) -> list[Token]:
    regex_maestra = "|".join(
        f"(?P<{nombre}>{patron})" for nombre, patron in ESPECIFICACION_TOKENS
    )
    tokens: list[Token] = []
    linea_actual = 1

    for coincidencia in re.finditer(regex_maestra, codigo_fuente):
        tipo = coincidencia.lastgroup
        valor = coincidencia.group()

        if tipo == "FIN_ACCION":
            tokens.append(Token(tipo, "\\n", linea_actual))
            linea_actual += 1
        elif tipo == "ESPACIO":
            continue
        elif tipo == "ERROR":
            raise SyntaxError(
                f"[Error Léxico] Línea {linea_actual}: carácter inesperado '{valor}'"
            )
        else:
            tokens.append(Token(tipo, valor, linea_actual))

    tokens.append(Token("EOF", "EOF", linea_actual))
    return tokens


# --- DEFINICIÓN DE NODOS DEL AST ---
class ASTNode:
    pass


class Literal(ASTNode):
    def __init__(self, value):
        self.value = value


class BinOp(ASTNode):
    def __init__(self, left, op, right):
        self.left = left
        self.op = op
        self.right = right


class Variable(ASTNode):
    def __init__(self, name):
        self.name = name


class Block(ASTNode):
    def __init__(self, statements: list[ASTNode]):
        self.statements = statements


class If(ASTNode):
    def __init__(
        self,
        condition: ASTNode,
        then_block: Block,
        else_block: Block | None = None,
    ):
        self.condition = condition
        self.then_block = then_block
        self.else_block = else_block


class While(ASTNode):
    def __init__(self, condition: ASTNode, body: Block):
        self.condition = condition
        self.body = body


class Assign(ASTNode):
    def __init__(self, name, value):
        self.name = name
        self.value = value


class Print(ASTNode):
    def __init__(self, expression):
        self.expression = expression


# --- ANALIZADOR SEMÁNTICO ---
class SemanticAnalyzer:
    def __init__(self):
        self.defined_vars: set[str] = set()

    def visit(self, node: ASTNode):
        method_name = f"visit_{type(node).__name__}"
        visitor = getattr(self, method_name, self.generic_visit)
        return visitor(node)

    def generic_visit(self, node: ASTNode):
        raise NotImplementedError(f"Sin regla semántica para {type(node).__name__}")

    def visit_Assign(self, node: Assign):
        self.visit(node.value)
        self.defined_vars.add(node.name)

    def visit_Variable(self, node: Variable):
        if node.name not in self.defined_vars:
            raise NameError(
                f"[Error Semántico] Variable '{node.name}' usada antes de asignarse."
            )

    def visit_Literal(self, node: Literal):
        pass

    def visit_BinOp(self, node: BinOp):
        self.visit(node.left)
        self.visit(node.right)

    def visit_Print(self, node: Print):
        self.visit(node.expression)

    def visit_Block(self, node: Block):
        for stmt in node.statements:
            self.visit(stmt)

    def visit_If(self, node: If):
        self.visit(node.condition)
        self.visit(node.then_block)
        if node.else_block is not None:
            self.visit(node.else_block)

    def visit_While(self, node: While):
        self.visit(node.condition)
        self.visit(node.body)


# --- ANALIZADOR SINTÁCTICO (PASOS 3 AL 6 + EXPRESIONES Y BLOQUES) ---
class Parser:
    def __init__(self, tokens: list[Token]):
        self.tokens = tokens
        self.pos = 0

    def current_token(self) -> Token:
        if self.pos < len(self.tokens):
            return self.tokens[self.pos]
        return Token("EOF", "EOF", -1)

    def peek_type(self) -> str:
        return self.current_token().tipo

    def peek_value(self) -> str:
        return self.current_token().valor

    # Paso 3: Avanzar por los tokens con consume
    def consume(self, expected_type: str, expected_value: str | None = None) -> Token:
        tok = self.current_token()
        if tok.tipo == expected_type and (
            expected_value is None or tok.valor == expected_value
        ):
            self.pos += 1
            return tok
        raise SyntaxError(
            f"[Error Sintáctico] Línea {tok.linea}: se esperaba {expected_type}"
            f"{f' ({expected_value})' if expected_value else ''}, "
            f"pero se obtuvo {tok.tipo} ('{tok.valor}')"
        )

    def skip_newlines(self):
        while self.peek_type() == "FIN_ACCION":
            self.pos += 1

    # Paso 4: Analizar todo el código con parse
    def parse(self) -> Block:
        statements: list[ASTNode] = []
        self.skip_newlines()
        while self.peek_type() != "EOF":
            statements.append(self.parse_statement())
            self.skip_newlines()
        return Block(statements)

    # Paso 5: Analizar sentencias (statements)
    def parse_statement(self) -> ASTNode:
        tok = self.current_token()

        if tok.tipo == "ESC":
            return self.parse_print_statement()

        if tok.tipo == "RESERVADA" and tok.valor == "si":
            self.consume("RESERVADA", "si")
            condition = self.parse_expression()
            then_block = self.parse_block()
            return If(condition, then_block, None)

        if tok.tipo == "RESERVADA" and tok.valor == "mientras":
            self.consume("RESERVADA", "mientras")
            condition = self.parse_expression()
            body = self.parse_block()
            return While(condition, body)

        if tok.tipo == "ID_VAR":
            return self.parse_assignment()

        raise SyntaxError(
            f"[Error Sintáctico] Línea {tok.linea}: instrucción inesperada "
            f"{tok.tipo} ('{tok.valor}')"
        )

    # Paso 6: Analizar asignaciones (assignments)
    def parse_assignment(self) -> Assign:
        var_name = self.consume("ID_VAR").valor
        self.consume("ASIG")  # ':'
        value = self.parse_expression()
        return Assign(var_name, value)

    # Paso 7: Analizar sentencias de impresión (print_statement)
    def parse_print_statement(self) -> Print:
        self.consume("ESC")  # '~esc'
        expr = self.parse_expression()
        return Print(expr)

    def parse_block(self) -> Block:
        self.consume("ABRE_BLOQUE")  # '->'
        self.skip_newlines()
        statements: list[ASTNode] = []
        while self.peek_type() not in ("CIERRA_BLOQUE", "EOF"):
            statements.append(self.parse_statement())
            self.skip_newlines()
        self.consume("CIERRA_BLOQUE")  # '<-'
        return Block(statements)

    # Paso 8: Analizar expresiones (expression)
    def parse_expression(self) -> ASTNode:
        left = self.parse_arith()
        while self.peek_type() == "OP_REL":
            op = self.consume("OP_REL").valor
            right = self.parse_arith()
            left = BinOp(left, op, right)
        return left

    def parse_arith(self) -> ASTNode:
        left = self.parse_term()
        while self.peek_type() == "OP_ARIT" and self.peek_value() in ("+", "-"):
            op = self.consume("OP_ARIT").valor
            right = self.parse_term()
            left = BinOp(left, op, right)
        return left

    def parse_term(self) -> ASTNode:
        left = self.parse_factor()
        while self.peek_type() == "OP_ARIT" and self.peek_value() in ("*", "/", "\\"):
            op = self.consume("OP_ARIT").valor
            right = self.parse_factor()
            left = BinOp(left, op, right)
        return left

    # Paso 9: Analizar términos (term): números, variables y paréntesis
    def parse_factor(self) -> ASTNode:
        tok = self.current_token()
        if tok.tipo == "ENTERO":
            self.consume("ENTERO")
            return Literal(int(tok.valor))
        if tok.tipo == "DECIMAL":
            self.consume("DECIMAL")
            return Literal(float(tok.valor))
        if tok.tipo == "CADENA":
            self.consume("CADENA")
            return Literal(tok.valor[1:-1])
        if tok.tipo == "CARACTER":
            self.consume("CARACTER")
            return Literal(tok.valor[1:-1])
        if tok.tipo == "ID_VAR":
            self.consume("ID_VAR")
            return Variable(tok.valor)
        if tok.tipo == "PAREN_IZQ":
            self.consume("PAREN_IZQ")
            expr = self.parse_expression()
            self.consume("PAREN_DER")
            return expr
        raise SyntaxError(
            f"[Error Sintáctico] Línea {tok.linea}: expresión inválida "
            f"{tok.tipo} ('{tok.valor}')"
        )


if __name__ == "__main__":
    ejemplo = """
    x : 5
    ~esc x + 3
    """
    tokens = lexer(ejemplo)
    ast = Parser(tokens).parse()
    SemanticAnalyzer().visit(ast)
    print("AST generado correctamente con", len(ast.statements), "sentencias.")