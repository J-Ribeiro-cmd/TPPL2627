import ply.lex as lex

reserved = {
    'PROGRAM' : 'PROGRAM',
    'END' : 'END',
    'STOP' : 'STOP',
    'INTEGER' : 'INTEGER',
    'REAL' : 'REAL',
    'LOGICAL' : 'LOGICAL',
    'IF' : 'IF',
    'THEN' : 'THEN',
    'ELSE' : 'ELSE',
    'ELSEIF' : 'ELSEIF',
    'ENDIF' : 'ENDIF',
    'DO' : 'DO',
    'CONTINUE' : 'CONTINUE',
    'GOTO' : 'GOTO',
    'GO' : 'GO',            # para 'GO TO 10' (o TO e um ID; o parser verifica que vale 'TO')
    'READ' : 'READ',
    'PRINT' : 'PRINT',
    'FUNCTION' : 'FUNCTION',
    'SUBROUTINE' : 'SUBROUTINE',
    'CALL' : 'CALL',
    'RETURN' : 'RETURN',
}

tokens = ['ID', 'NEWLINE',
    'INT', 'LABEL', 'REALNUM', 'STRING',
    'TRUE', 'FALSE', 'EQ', 'NE',
    'LT', 'LE', 'GT', 'GE', 'AND',
    'OR', 'NOT', 'POW'
] + list(reserved.values())

literals = "+-*/=(),"

t_TRUE = r'\.[Tt][Rr][Uu][Ee]\.'
t_FALSE = r'\.[Ff][Aa][Ll][Ss][Ee]\.'

t_EQ = r'\.[Ee][Qq]\.'
t_NE = r'\.[Nn][Ee]\.'
t_LT = r'\.[Ll][Tt]\.'
t_LE = r'\.[Ll][Ee]\.'
t_GT = r'\.[Gg][Tt]\.'
t_GE = r'\.[Gg][Ee]\.'

t_AND = r'\.[Aa][Nn][Dd]\.'
t_OR = r'\.[Oo][Rr]\.'
t_NOT = r'\.[Nn][Oo][Tt]\.'

t_POW = r'\*\*'

t_ignore_COMMENT = r'![^\n]*'      # ! em qualquer posicao, ate ao fim da linha

# Tem de ser a primeira funcao, pois o NEWLINE também começa por \n (o ply testa as funções pela ordem do ficheiro).
# Comentario: linha cujo primeiro caracter não branco é '*', ou C/c seguido de espaco, tab ou fim de linha.
# Excecao: C seguido de = ou ( (mesmo com espaços pelo meio) é código, ex: 'C = 2', 'C(1) = 3'
# Apaga a linha toda ([^\n]* no fim), mas nao o \n final: a linha seguinte pode ser outro comentario.
def t_COMENTARIO(t):
    r'\n+[ \t]*(\*|[Cc](?![ \t]*[=(])(?=[ \t\n]))[^\n]*' #pelo menos um \n no inicio, para garantir que * ou C/c é o primeiro caracter da linha, podendo ter espaços antes; o C tem de ser seguido de espaço, tab ou fim de linha (o * não precisa)
    t.lexer.lineno += t.value.count('\n')

def t_ID(t):
    r'[A-Za-z][A-Za-z0-9_]*'                    #primeiro caracter tem que ser um letra, depois letras ou digitos ou _
    t.value = t.value.upper()
    t.type = reserved.get(t.value, 'ID')        #procura a palavra no dicionário. Se estiver lá o tipo do token é uma palavra reservada, se não é do tipo ID
    return t

def t_NEWLINE(t):
    r'\n+'
    t.lexer.lineno += len(t.value)
    return t

# Tem de vir antes do t_INT, pois ambas as duas regras começam com dígitos. Aceita 3.14, 3., .5, 1.0E-3 e no ultimo caso 2E5,
# o lookhead resolve: 1.EQ.2 (o ponto nao pode ser seguido de letras e outro ponto).
def t_REALNUM(t):
    r'(\d+\.(?![A-Za-z]+\.)\d*|\.\d+)([Ee][+-]?\d+)?|\d+[Ee][+-]?\d+' 
    t.value = float(t.value)
    return t

# Um inteiro que e a primeira coisa da linha e um LABEL (ex: 10 CONTINUE).
def t_INT(t):
    r'\d+'
    inicio_linha = t.lexer.lexdata.rfind('\n', 0, t.lexpos) + 1 #procura o último \n antes do número. O +1 dá a posição do primeiro caracter da linha.
    if t.lexer.lexdata[inicio_linha:t.lexpos].strip() == '': #texto entre o inicio da linha e o número
        t.type = 'LABEL'                                     #se esse texto for só espaços (ou nada), o número é a primeira coisa da linha e o tipo passa a LABEL(para depois outras instruções poderem saltar para lá ou referirem se a ela)
    t.value = int(t.value)  #converte para inteiro
    return t

# '' dentro da string representa uma aspa: 'It''s' -> It's
def t_STRING(t):
    r"'([^'\n]|'')*'"  #qualquer caracter que não seja plica nem quebra de linha. Aceita duas plicas seguidas, isto zero ou mais vezes
    t.value = t.value[1:-1].replace("''", "'")  #'It''s' tira a primeira e a ultima plica e fica It''s. Para o caso  It''s: converte as plicas duplas em simples, e fica It's
    return t

# Só é usada quando t_STRING falhar: aspa sem a aspa final na mesma linha
def t_STRING_ABERTA(t):
    r"'[^\n]*" #uma plica e tudo até ao fim da linha
    erro_lexico(t, f"string nao fechada {t.value}")

t_ignore = ' \t'    #só atua entre tokens, salta os espaços

#Aplicado quando nenhuma regra encaixa
def t_error(t):
    erro_lexico(t, f"caracter ilegal '{t.value[0]}'")
    t.lexer.skip(1)

# Os erros ficam guardados em lexer.erros, para o compilador saber que os houve
# e nao gerar o .vm. Continuamos a analise para mostrar todos os erros de uma vez.
def erro_lexico(t, mensagem):
    texto = f"Erro lexico na linha {t.lexer.lineno}: {mensagem}"
    t.lexer.erros.append(texto)
    print(texto)

lexer = lex.lex()
lexer.erros = []

# Prepara o lexer para um novo programa. O parser tambem deve usar esta funcao:
#   preparar(codigo); parser.parse(lexer=lexer, tokenfunc=proximo_token)
def preparar(codigo):
    if not codigo.endswith('\n'):  # garante que a ultima linha termina em \n
        codigo += '\n'
    lexer.erros = []               # limpa os erros de um programa anterior
    lexer.ultimo_tipo = None       # ainda nao foi devolvido nenhum token
    lexer.lineno = 0               # compensa o \n extra do inicio
    lexer.input('\n' + codigo)     # o \n inicial deixa a 1a linha ser comentario
    return lexer

# Devolve o proximo token, deitando fora os NEWLINE que nao terminam uma instrucao:
#  - os do inicio do ficheiro (o \n do preparar(), linhas em branco, comentarios);
#  - os repetidos (linhas em branco, mesmo com espacos, entre duas instrucoes).
# Assim o parser recebe exatamente um NEWLINE no fim de cada instrucao.
# O parser deve usar: parser.parse(lexer=lexer, tokenfunc=proximo_token)
def proximo_token():
    tok = lexer.token()
    while tok is not None and tok.type == 'NEWLINE' and lexer.ultimo_tipo in (None, 'NEWLINE'):
        tok = lexer.token()
    if tok is not None:
        lexer.ultimo_tipo = tok.type
    return tok

# Devolve a lista de tokens (util para testar o lexer sozinho)
def tokenizar(codigo):
    preparar(codigo)
    resultado = []
    tok = proximo_token()
    while tok is not None:
        resultado.append(tok)
        tok = proximo_token()
    return resultado


# Teste: só corre quando executamos este ficheiro diretamente
if __name__ == '__main__':
    codigo = """C comentario na primeira linha
* comentario com asterisco
X = 3.14 + 3. + 1.0E-3 + 2E5
IF (N.EQ.2 .AND. 1.EQ.N) GOTO 10
PRINT *, 'It''s', 'abc
   10 CONTINUE
DO 20 I = 1, N
Y = 1 @ 2
C = 2
STOP
END"""
    for tok in tokenizar(codigo):
        print(tok)
    print(f"{len(lexer.erros)} erro(s) lexico(s)")