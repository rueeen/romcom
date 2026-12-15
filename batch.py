"""Administrar los trabajos locales de Gemini."""

import argparse
import gemini_batch as batch
from personaje import cargar_env


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("limpiar")
    sub.add_parser("estado").add_argument("id", nargs="?")
    collect = sub.add_parser("recoger")
    group = collect.add_mutually_exclusive_group()
    group.add_argument("id", nargs="?")
    group.add_argument("--todos", action="store_true")
    collect.add_argument("--rehacer", action="store_true")
    sub.add_parser("cancelar").add_argument("id")
    retry = sub.add_parser("reintentar")
    retry.add_argument("id")
    retry.add_argument("--si", action="store_true")
    retry.set_defaults(esperar=False, limit=None, dry_run=False)
    args = parser.parse_args(argv)
    if args.command == "limpiar":
        return batch.clean()
    cargar_env()
    jobs = batch.read(batch.JOBS)
    if args.id:
        name = args.id if args.id.startswith("batches/") else "batches/" + args.id
        if name not in jobs:
            parser.error("Trabajo desconocido")
        jobs = {name: jobs[name]}
    if not jobs:
        print("Sin trabajos locales")
    for job in jobs.values():
        if args.command == "cancelar":
            return batch.cancel(job)
        if args.command == "reintentar":
            args.rehacer = job["rehacer"]
            failed = [
                job["tareas"][k]
                for k in job.get("fallidas", [])
                if args.rehacer or not (batch.ROOT / k).exists()
            ]
            return batch.submit(job["script"], job["etapa"], failed, args)
        batch.refresh(job)
        batch.status(job)
        if args.command == "recoger":
            batch.collect(job, args.rehacer)


if __name__ == "__main__":
    main()
