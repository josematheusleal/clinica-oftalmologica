INSERT INTO convenios (nome, desconto_percentual)
VALUES ('Particular', 0.00)
ON CONFLICT (nome) DO NOTHING;

INSERT INTO categorias (nome, tipo)
VALUES
    ('Armações', 'PRODUTO'),
    ('Lentes Oftálmicas', 'PRODUTO'),
    ('Lentes de Contato', 'PRODUTO'),
    ('Insumos Clínicos', 'PRODUTO'),
    ('Consultas', 'SERVICO'),
    ('Exames', 'SERVICO'),
    ('Procedimentos', 'SERVICO')
ON CONFLICT (nome) DO NOTHING;
