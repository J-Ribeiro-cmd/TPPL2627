# Analisador sintatico do Fortran 77 (formato livre), com ply.yacc.
# Uso:  python3 src/parser.py programa.f
#
# Passo 1: estrutura do programa e declaracoes.
# Passo 2: labels, atribuicoes e expressoes.
#
#   programa     : linhas_vazias PROGRAM ID fim declaracoes instrucoes END fim
#   linhas_vazias: (vazio) | linhas_vazias NEWLINE
#   fim          : NEWLINE | fim NEWLINE
#   declaracoes  : (vazio) | declaracoes declaracao
#   declaracao   : tipo lista_vars fim
#   tipo         : INTEGER | REAL | LOGICAL
#   lista_vars   : var | lista_vars ',' var
#   var          : ID | ID '(' INT ')'
#
#   instrucoes   : (vazio) | instrucoes instrucao
#   instrucao    : comando fim | INT comando fim        (o INT no inicio e o label)
#   comando      : atribuicao
#   atribuicao   : alvo '=' expr
#   alvo         : ID | ID '(' lista_expr ')'
#   expr         : expr OR expr | expr AND expr | NOT expr
#                | expr EQ expr | ... | expr GE expr
#                | expr '+' expr | expr '-' expr | expr '*' expr | expr '/' expr | expr POW expr
#                | '-' expr | '+' expr | '(' expr ')'
#                | INT | REALNUM | TRUE | FALSE | STRING | ID | ID '(' lista_expr ')'
#   lista_expr   : expr | lista_expr ',' expr
#
# A gramatica das expressoes e ambigua; as prioridades estao na tabela precedence (como na semana 11).
#
# A arvore e feita com tuplos, como nos exemplos das aulas, ex: ('PROGRAMA', nome, decls, instrs)
import sys
import ply.yacc as yacc
from lexer import tokens, literals, lexer, tirar_comentarios


# ---------- estrutura do programa ----------

def p_programa(p):
    "programa : linhas_vazias PROGRAM ID fim declaracoes instrucoes END fim"
    p[0] = ('PROGRAMA', p[3], p[5], p[6])

# Linhas em branco (ou so com comentarios) antes do PROGRAM.
def p_linhas_vazias_vazio(p):
    "linhas_vazias : "
    pass

def p_linhas_vazias(p):
    "linhas_vazias : linhas_vazias NEWLINE"
    pass

# Fim de uma instrucao: um ou mais NEWLINE (as linhas em branco a seguir ficam aqui).
def p_fim(p):
    """fim : NEWLINE
           | fim NEWLINE"""
    pass


# ---------- declaracoes ----------

def p_declaracoes_vazio(p):
    "declaracoes : "
    p[0] = []

def p_declaracoes(p):
    "declaracoes : declaracoes declaracao"
    p[0] = p[1] + [p[2]]

def p_declaracao(p):
    "declaracao : tipo lista_vars fim"
    p[0] = ('DECL', p[1], p[2])

def p_tipo(p):
    """tipo : INTEGER
            | REAL
            | LOGICAL"""
    p[0] = p[1]

def p_lista_vars_um(p):
    "lista_vars : var"
    p[0] = [p[1]]

def p_lista_vars(p):
    "lista_vars : lista_vars ',' var"
    p[0] = p[1] + [p[3]]

def p_var_simples(p):
    "var : ID"
    p[0] = ('VAR', p[1])

def p_var_array(p):
    "var : ID '(' INT ')'"
    p[0] = ('ARRAY', p[1], p[3])


# ---------- instrucoes ----------

def p_instrucoes_vazio(p):
    "instrucoes : "
    p[0] = []

def p_instrucoes(p):
    "instrucoes : instrucoes instrucao"
    p[0] = p[1] + [p[2]]

# Cada instrucao fica como (label, comando); label e None quando nao tem.
def p_instrucao(p):
    "instrucao : comando fim"
    p[0] = (None, p[1])

# Um INT no inicio da instrucao so pode ser um label (nenhum comando comeca por um numero).
def p_instrucao_label(p):
    "instrucao : INT comando fim"
    p[0] = (p[1], p[2])

def p_comando(p):
    "comando : atribuicao"
    p[0] = p[1]

def p_atribuicao(p):
    "atribuicao : alvo '=' expr"
    p[0] = ('ATRIB', p[1], p[3])

def p_alvo_var(p):
    "alvo : ID"
    p[0] = ('VAR', p[1])

def p_alvo_array(p):
    "alvo : ID '(' lista_expr ')'"
    p[0] = ('INDICE', p[1], p[3])


# ---------- expressoes ----------

# Da menor para a maior prioridade (como no Fortran):
#   .OR.  <  .AND.  <  .NOT.  <  relacionais  <  + -  <  * /  <  **
# Os relacionais sao nonassoc: A .LT. B .LT. C e erro. ** associa a direita: 2**3**2 = 2**(3**2).
precedence = (
    ('left', 'OR'),
    ('left', 'AND'),
    ('right', 'NOT'),
    ('nonassoc', 'EQ', 'NE', 'LT', 'LE', 'GT', 'GE'),
    ('left', '+', '-'),
    ('left', '*', '/'),
    ('right', 'POW'),
)

def p_expr_binaria(p):
    """expr : expr OR expr
            | expr AND expr
            | expr EQ expr
            | expr NE expr
            | expr LT expr
            | expr LE expr
            | expr GT expr
            | expr GE expr
            | expr '+' expr
            | expr '-' expr
            | expr '*' expr
            | expr '/' expr
            | expr POW expr"""
    p[0] = ('BINOP', p[2].upper(), p[1], p[3])

def p_expr_not(p):
    "expr : NOT expr"
    p[0] = ('NOT', p[2])

# O menos unario fica com a prioridade do '-' (a da ultima regra), como no Fortran: -A**2 = -(A**2)
def p_expr_sinal(p):
    """expr : '-' expr
            | '+' expr"""
    if p[1] == '-':
        p[0] = ('NEG', p[2])
    else:
        p[0] = p[2]

def p_expr_parenteses(p):
    "expr : '(' expr ')'"
    p[0] = p[2]

def p_expr_int(p):
    "expr : INT"
    p[0] = ('INT', p[1])

def p_expr_real(p):
    "expr : REALNUM"
    p[0] = ('REAL', p[1])

def p_expr_logico(p):
    """expr : TRUE
            | FALSE"""
    p[0] = ('LOGICO', p[1].upper() == '.TRUE.')

def p_expr_string(p):
    "expr : STRING"
    p[0] = ('STRING', p[1])

def p_expr_var(p):
    "expr : ID"
    p[0] = ('VAR', p[1])

# NUMS(I) e MOD(N, 2) escrevem-se da mesma maneira: so a analise semantica,
# olhando para as declaracoes, sabe se e um array ou uma funcao.
def p_expr_indice_ou_funcao(p):
    "expr : ID '(' lista_expr ')'"
    p[0] = ('INDICE', p[1], p[3])

def p_lista_expr_um(p):
    "lista_expr : expr"
    p[0] = [p[1]]

def p_lista_expr(p):
    "lista_expr : lista_expr ',' expr"
    p[0] = p[1] + [p[3]]


# ---------- erros ----------

# Tal como no lexer, os erros ficam guardados (em parser.erros) para o compilador saber que os houve.
def p_error(p):
    if p is None:
        texto = "Erro sintatico: fim de ficheiro inesperado"
    elif p.type == 'NEWLINE':
        texto = f"Erro sintatico na linha {p.lineno}: fim de linha inesperado"
    else:
        texto = f"Erro sintatico na linha {p.lineno}: token inesperado {p.value!r}"
    parser.erros.append(texto)
    print(texto)


parser = yacc.yacc()
parser.erros = []


# Analisa um programa e devolve a arvore (ou None se houver erro).
def analisar(codigo):
    lexer.erros = []
    lexer.lineno = 1
    parser.erros = []
    return parser.parse(tirar_comentarios(codigo), lexer=lexer)


if __name__ == '__main__':
    with open(sys.argv[1]) as f:
        arvore = analisar(f.read())
    print(arvore)
