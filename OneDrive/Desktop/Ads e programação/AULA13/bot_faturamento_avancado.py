import asyncio
import csv
import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import queue
import random
import threading
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_fixed


class RedeInstavelError(Exception):
    pass


def configurar_logger(log_path: Path) -> logging.Logger:
    logger = logging.getLogger("bot_faturamento_avancado")
    logger.setLevel(logging.INFO)
    logger.handlers.clear()

    handler = RotatingFileHandler(
        filename=log_path,
        maxBytes=1024 * 1024,
        backupCount=3,
        encoding="utf-8",
    )
    formatter = logging.Formatter(
        "%(asctime)s | %(levelname)s | %(threadName)s | %(message)s"
    )
    handler.setFormatter(formatter)
    logger.addHandler(handler)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    logger.addHandler(console)
    return logger


def limpar_nota(valor: str | None) -> float:
    if valor is None:
        return 0.0
    texto = valor.strip().upper()
    if texto in ("", "FALTOU", "N/A", "NA", "NONE", "NULL", "-"):
        return 0.0
    texto = texto.replace(",", ".")
    try:
        return float(texto)
    except ValueError:
        return 0.0


def calcular_media_bimestre(nota: float, tf: float) -> float:
    return ((nota * 8.0) + (tf * 2.0)) / 10.0


def obter_coluna(linha: dict[str, str], candidatos: list[str]) -> str:
    normalizado = {k.strip().lower(): v for k, v in linha.items() if k is not None}
    for nome in candidatos:
        chave = nome.strip().lower()
        if chave in normalizado:
            return normalizado[chave] or ""
    return ""


@retry(
    stop=stop_after_attempt(3),
    wait=wait_fixed(0.3),
    retry=retry_if_exception_type(RedeInstavelError),
    reraise=True,
)
async def enviar_nota_portal_async(
    aluno: str, media_final: float, situacao: str, logger: logging.Logger
) -> None:
    await asyncio.sleep(0.05)
    if random.random() < 0.45:
        logger.warning(f"Falha temporaria de rede ao enviar {aluno} para o portal.")
        raise RedeInstavelError(f"Timeout/instabilidade no portal para {aluno}")
    logger.info(
        f"Portal atualizado | Aluno: {aluno} | Media Final: {media_final:.2f} | Situacao: {situacao}"
    )


def produtor(
    csv_path: Path,
    fila: queue.Queue,
    num_consumidores: int,
    logger: logging.Logger,
    limite_alunos: int = 10,
) -> None:
    try:
        with csv_path.open("r", encoding="utf-8-sig", newline="") as arquivo:
            leitor = csv.DictReader(arquivo, delimiter=";")
            total_enfileirados = 0
            for linha in leitor:
                if total_enfileirados >= limite_alunos:
                    break
                fila.put(linha)
                total_enfileirados += 1
            logger.info(f"Produtor enfileirou {total_enfileirados} alunos de {csv_path}.")
    finally:
        for _ in range(num_consumidores):
            fila.put(None)


def consumidor(fila: queue.Queue, logger: logging.Logger) -> None:
    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        while True:
            item = fila.get()
            if item is None:
                fila.task_done()
                break

            try:
                aluno = obter_coluna(item, ["aluno", "nome", "estudante"]).strip() or "SEM_NOME"
                n1 = limpar_nota(obter_coluna(item, ["nota1", "n1", "nota_b1", "b1_nota", "nota 1"]))
                tf1 = limpar_nota(obter_coluna(item, ["tf1", "trabalho1", "tf_b1", "b1_tf", "tf 1"]))
                n2 = limpar_nota(obter_coluna(item, ["nota2", "n2", "nota_b2", "b2_nota", "nota 2"]))
                tf2 = limpar_nota(obter_coluna(item, ["tf2", "trabalho2", "tf_b2", "b2_tf", "tf 2"]))

                media_b1 = calcular_media_bimestre(n1, tf1)
                media_b2 = calcular_media_bimestre(n2, tf2)
                media_final = (media_b1 + media_b2) / 2.0
                situacao = "APROVADO" if media_final >= 6.0 else "REPROVADO"

                logger.info(
                    f"Processado {aluno} | B1: {media_b1:.2f} | B2: {media_b2:.2f} | Final: {media_final:.2f} ({situacao})"
                )

                try:
                    loop.run_until_complete(
                        enviar_nota_portal_async(aluno, media_final, situacao, logger)
                    )
                except RedeInstavelError:
                    logger.error(
                        f"Falha definitiva apos 3 tentativas ao lancar nota de {aluno} ({situacao})."
                    )
            finally:
                fila.task_done()
    finally:
        loop.close()


def main() -> None:
    base_dir = Path(__file__).resolve().parent
    log_path = base_dir / "app_rpa.log"
    csv_path = base_dir.parent / "AULA07" / "notas_alunos.csv"

    logger = configurar_logger(log_path)
    fila: queue.Queue = queue.Queue()
    num_consumidores = 3

    t_produtor = threading.Thread(
        target=produtor,
        args=(csv_path, fila, num_consumidores, logger, 10),
        name="Produtor-1",
    )
    consumidores = [
        threading.Thread(
            target=consumidor,
            args=(fila, logger),
            name=f"Consumidor-{i + 1}",
        )
        for i in range(num_consumidores)
    ]

    t_produtor.start()
    for t in consumidores:
        t.start()

    t_produtor.join()
    fila.join()
    for t in consumidores:
        t.join()

    logger.info("Execucao do Lab 13 finalizada.")


if __name__ == "__main__":
    main()