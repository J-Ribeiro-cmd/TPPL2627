import re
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

# Comentario com ! em qualquer posicao, ate ao fim da linha. A funcao nao faz return, por isso o texto e deitado fora.
# (os comentarios de linha com C ou * sao tirados antes, no preparar())
def t_COMENTARIO(t):
    r'![^\n]*'

def t_ID(t):
    r'[A-Za-z][A-Za-z0-9_]*'                    #primeiro caracter tem que ser um letra, depois letras ou digitos ou _
    t.value = t.value.upper()
    t.type = reserved.get(t.value, 'ID')        #procura a palavra no dicionário. Se estiver lá o tipo do token é uma palavra reservada, se não é do tipo ID
    return t

def t_NEWLINE(t):
    r'\n+'
    t.lexer.lineno += len(t.value)
    return t

# Tem de vir antes do t_INT, pois ambas as regras começam com dígitos. Aceita 3.14, .5, 1.0E-3, 3.E5 e 2E5.
# Depois do ponto tem de vir um digito (ou o expoente): assim 1.EQ.2 da INT EQ INT. Por isso o real '3.' sozinho nao e aceite (escrever 3.0).
def t_REALNUM(t):
    r'(\d+\.\d+|\.\d+)([Ee][+-]?\d+)?|\d+\.?[Ee][+-]?\d+' 
    t.value = float(t.value)
    return t

# Um inteiro que e a primeira coisa da instrucao passa a LABEL no proximo_token() (ex: 10 CONTINUE).
def t_INT(t):
    r'\d+'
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

# Tira os comentarios de linha: o primeiro caracter nao branco e '*', ou C/c seguido de espaco, tab ou fim de linha.
# Excecao: C seguido de = ou ( (mesmo com espacos pelo meio) e codigo, ex: 'C = 2', 'C(1) = 3'
# Devolve o texto ja limpo (e usado pelo preparar() e pelo parser).
def tirar_comentarios(codigo):
    linhas = []
    for linha in codigo.split('\n'):
        e_asterisco = re.match(r'\s*\*', linha)
        e_c = re.match(r'\s*[Cc](\s|$)', linha) and not re.match(r'\s*[Cc]\s*[=(]', linha)
        if e_asterisco or e_c:
            linhas.append('')        # linha de comentario: fica vazia (mantem a contagem de linhas)
        else:
            linhas.append(linha)
    codigo = '\n'.join(linhas)
    if not codigo.endswith('\n'):  # garante que a ultima linha termina em \n
        codigo += '\n'
    return codigo

# Prepara o lexer para um novo programa (usado para testar o lexer sozinho, com tokenizar()).
# O parser nao usa esta funcao: faz parser.parse(tirar_comentarios(codigo), lexer=lexer).
def preparar(codigo):
    codigo = tirar_comentarios(codigo)
    lexer.erros = []               # limpa os erros de um programa anterior
    lexer.ultimo_tipo = None       # ainda nao foi devolvido nenhum token
    lexer.lineno = 1
    lexer.input(codigo)
    return lexer

# Devolve o proximo token, deitando fora os NEWLINE que nao terminam uma instrucao:
#  - os do inicio do ficheiro (linhas em branco, comentarios);
#  - os repetidos (linhas em branco, mesmo com espacos, entre duas instrucoes).
# Assim recebe-se exatamente um NEWLINE no fim de cada instrucao.
# So e usada para testar o lexer sozinho (tokenizar). O parser nao precisa dela:
# a gramatica aceita NEWLINEs repetidos e trata o INT no inicio da linha como label.
def proximo_token():
    tok = lexer.token()
    while tok is not None and tok.type == 'NEWLINE' and lexer.ultimo_tipo in (None, 'NEWLINE'):
        tok = lexer.token()
    if tok is not None and tok.type == 'INT' and lexer.ultimo_tipo in (None, 'NEWLINE'):
        tok.type = 'LABEL'           # inteiro no inicio da instrucao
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
X = 3.14 + 3.0 + 1.0E-3 + 2E5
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