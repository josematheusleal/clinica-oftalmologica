class ErroDominio(Exception):
    pass


class ErroValidacao(ErroDominio):
    pass


class ErroEntidadeNaoEncontrada(ErroDominio):
    pass


class ErroRegistroDuplicado(ErroDominio):
    pass


class ErroRegraNegocio(ErroDominio):
    pass


class ErroEstoqueInsuficiente(ErroRegraNegocio):
    pass


class ErroConflitoAgenda(ErroRegraNegocio):
    pass


class ErroAcessoNegado(ErroDominio):
    pass


class ErroConfiguracao(ErroDominio):
    pass
