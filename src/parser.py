# Analisador sintatico do Fortran 77 (formato livre), com ply.yacc.
# Uso:  python3 src/parser.py programa.f
#
# Passo 1: estrutura do programa e declaracoes.
# Passo 2: labels, atribuicoes e expressoes.
# Passo 3: IF (logico e em bloco), DO, GOTO, CONTINUE, STOP, READ e PRINT.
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
#   comando      : simples | if_logico | if_bloco | do
#   simples      : atribuicao | goto | CONTINUE | STOP | read | print
#   if_logico    : IF '(' cond ')' simples
#   if_bloco     : IF '(' cond ')' THEN fim instrucoes elseifs else fim_if
#   elseifs      : (vazio) | elseifs elseif
#   elseif       : ELSEIF '(' cond ')' THEN fim instrucoes | ELSE IF '(' cond ')' THEN fim instrucoes
#   else         : (vazio) | ELSE fim instrucoes
#   fim_if       : ENDIF | END IF
#   do           : DO INT ID '=' cond ',' cond | DO INT ID '=' cond ',' cond ',' cond
#   goto         : GOTO INT | GO ID INT                 (o ID tem de ser TO)
#   read         : READ '*' ',' lista_alvos
#   print        : PRINT '*' | PRINT '*' ',' lista_expr
#   lista_alvos  : alvo | lista_alvos ',' alvo
#   atribuicao   : alvo '=' cond
#   alvo         : ID | ID '(' lista_expr ')'
#   lista_expr   : cond | lista_expr ',' cond
#
#   cond         : cond OR tlogico | tlogico
#   tlogico      : tlogico AND flogico | flogico
#   flogico      : NOT flogico | exprel
#   exprel       : exp OPREL exp | exp            (OPREL = EQ NE LT LE GT GE)
#   exp          : exp '+' termo | exp '-' termo | '-' termo | '+' termo | termo
#   termo        : termo '*' fator | termo '/' fator | fator
#   fator        : base POW fator | base
#   base         : INT | REALNUM | TRUE | FALSE | STRING | ID | ID '(' lista_expr ')' | '(' cond ')'
#
# As prioridades estao na propria gramatica (um nivel por prioridade, como na aula).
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
    """comando : simples
               | if_logico
               | if_bloco
               | do"""
    p[0] = p[1]

# Instrucoes que cabem numa linha (sao as que podem vir depois de um IF logico).
def p_simples(p):
    """simples : atribuicao
               | goto
               | read
               | print"""
    p[0] = p[1]

def p_simples_continue(p):
    "simples : CONTINUE"
    p[0] = ('CONTINUE',)

def p_simples_stop(p):
    "simples : STOP"
    p[0] = ('STOP',)


# ---------- IF ----------

# IF (N .GT. 1) GOTO 20
def p_if_logico(p):
    "if_logico : IF '(' cond ')' simples"
    p[0] = ('IF_LOGICO', p[3], p[5])

# O IF em bloco fica como ('IF', [(condicao, instrucoes), ...], instrucoes_do_else)
# A primeira condicao e a do IF, as outras sao as dos ELSE IF. Sem ELSE, a ultima parte e [].
def p_if_bloco(p):
    "if_bloco : IF '(' cond ')' THEN fim instrucoes elseifs else fim_if"
    p[0] = ('IF', [(p[3], p[7])] + p[8], p[9])

def p_elseifs_vazio(p):
    "elseifs : "
    p[0] = []

def p_elseifs(p):
    "elseifs : elseifs elseif"
    p[0] = p[1] + [p[2]]

def p_elseif(p):
    "elseif : ELSEIF '(' cond ')' THEN fim instrucoes"
    p[0] = (p[3], p[7])

def p_elseif_separado(p):
    "elseif : ELSE IF '(' cond ')' THEN fim instrucoes"
    p[0] = (p[4], p[8])

def p_else_vazio(p):
    "else : "
    p[0] = []

def p_else(p):
    "else : ELSE fim instrucoes"
    p[0] = p[3]

def p_fim_if(p):
    """fim_if : ENDIF
              | END IF"""
    pass


# ---------- DO ----------

# DO 10 I = 1, N  ->  ('DO', 10, 'I', inicio, fim, passo)   (passo None quando nao aparece)
# O parser nao procura o fim do ciclo: quem junta o DO a instrucao com o label 10
# (e verifica que ela existe) e a analise semantica.
def p_do(p):
    "do : DO INT ID '=' cond ',' cond"
    p[0] = ('DO', p[2], p[3], p[5], p[7], None)

def p_do_passo(p):
    "do : DO INT ID '=' cond ',' cond ',' cond"
    p[0] = ('DO', p[2], p[3], p[5], p[7], p[9])


# ---------- GOTO ----------

def p_goto(p):
    "goto : GOTO INT"
    p[0] = ('GOTO', p[2])

# GO TO 10: o lexer da GO e o ID 'TO'
def p_goto_separado(p):
    "goto : GO ID INT"
    if p[2] != 'TO':
        texto = f"Erro sintatico na linha {p.lineno(2)}: esperava 'GO TO' e encontrou 'GO {p[2]}'"
        parser.erros.append(texto)
        print(texto)
    p[0] = ('GOTO', p[3])


# ---------- READ e PRINT ----------

# So o formato livre: READ *, ...  e  PRINT *, ...
def p_read(p):
    "read : READ '*' ',' lista_alvos"
    p[0] = ('READ', p[4])

def p_lista_alvos_um(p):
    "lista_alvos : alvo"
    p[0] = [p[1]]

def p_lista_alvos(p):
    "lista_alvos : lista_alvos ',' alvo"
    p[0] = p[1] + [p[3]]

def p_print_vazio(p):
    "print : PRINT '*'"
    p[0] = ('PRINT', [])

def p_print(p):
    "print : PRINT '*' ',' lista_expr"
    p[0] = ('PRINT', p[4])


# ---------- atribuicao ----------

def p_atribuicao(p):
    "atribuicao : alvo '=' cond"
    p[0] = ('ATRIB', p[1], p[3])

def p_alvo_var(p):
    "alvo : ID"
    p[0] = ('VAR', p[1])

def p_alvo_array(p):
    "alvo : ID '(' lista_expr ')'"
    p[0] = ('INDICE', p[1], p[3])


# ---------- expressoes (por niveis, como na aula) ----------
# Do nivel com menos prioridade para o com mais:
#   cond (.OR.) -> tlogico (.AND.) -> flogico (.NOT.) -> exprel (.EQ. .LT. ...)
#   -> exp (+ -) -> termo (* /) -> fator (**) -> base

def p_cond_or(p):
    "cond : cond OR tlogico"
    p[0] = ('BINOP', '.OR.', p[1], p[3])

def p_cond(p):
    "cond : tlogico"
    p[0] = p[1]

def p_tlogico_and(p):
    "tlogico : tlogico AND flogico"
    p[0] = ('BINOP', '.AND.', p[1], p[3])

def p_tlogico(p):
    "tlogico : flogico"
    p[0] = p[1]

def p_flogico_not(p):
    "flogico : NOT flogico"
    p[0] = ('NOT', p[2])

def p_flogico(p):
    "flogico : exprel"
    p[0] = p[1]

# exp OPREL exp (e nao exprel OPREL exp): assim A .LT. B .LT. C da erro, como no Fortran
def p_exprel_op(p):
    """exprel : exp EQ exp
              | exp NE exp
              | exp LT exp
              | exp LE exp
              | exp GT exp
              | exp GE exp"""
    p[0] = ('BINOP', p[2].upper(), p[1], p[3])

def p_exprel(p):
    "exprel : exp"
    p[0] = p[1]

def p_exp_op(p):
    """exp : exp '+' termo
           | exp '-' termo"""
    p[0] = ('BINOP', p[2], p[1], p[3])

# Sinal no inicio: -A**2 = -(A**2) e -A*B = -(A*B), como no Fortran
def p_exp_sinal(p):
    """exp : '-' termo
           | '+' termo"""
    if p[1] == '-':
        p[0] = ('NEG', p[2])
    else:
        p[0] = p[2]

def p_exp(p):
    "exp : termo"
    p[0] = p[1]

def p_termo_op(p):
    """termo : termo '*' fator
             | termo '/' fator"""
    p[0] = ('BINOP', p[2], p[1], p[3])

def p_termo(p):
    "termo : fator"
    p[0] = p[1]

# ** associa a direita: 2**3**2 = 2**(3**2). Por isso a recursao e do lado direito.
def p_fator_pow(p):
    "fator : base POW fator"
    p[0] = ('BINOP', '**', p[1], p[3])

def p_fator(p):
    "fator : base"
    p[0] = p[1]

def p_base_int(p):
    "base : INT"
    p[0] = ('INT', p[1])

def p_base_real(p):
    "base : REALNUM"
    p[0] = ('REAL', p[1])

def p_base_logico(p):
    """base : TRUE
            | FALSE"""
    p[0] = ('LOGICO', p[1].upper() == '.TRUE.')

def p_base_string(p):
    "base : STRING"
    p[0] = ('STRING', p[1])

def p_base_var(p):
    "base : ID"
    p[0] = ('VAR', p[1])

# NUMS(I) e MOD(N, 2) escrevem-se da mesma maneira: so a analise semantica sabe qual e.
def p_base_indice_ou_funcao(p):
    "base : ID '(' lista_expr ')'"
    p[0] = ('INDICE', p[1], p[3])

def p_base_parenteses(p):
    "base : '(' cond ')'"
    p[0] = p[2]


def p_lista_expr_um(p):
    "lista_expr : cond"
    p[0] = [p[1]]

def p_lista_expr(p):
    "lista_expr : lista_expr ',' cond"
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
    arvore = parser.parse(tirar_comentarios(codigo), lexer=lexer)
    if parser.erros:
        return None
    return arvore


if __name__ == '__main__':
    with open(sys.argv[1]) as f:
        arvore = analisar(f.read())
    print(arvore)