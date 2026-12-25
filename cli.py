"""Interface de linha de comando do SlideForge."""
import argparse
import os
import secrets
import sys
from pathlib import Path

from api_server import create_server
from generation import generate_plan
from pdf_export import make_pdf
from pptx_export import make_pptx
from storage import clean_name, load_project, load_settings, save_project
from themes import THEMES
from version import __version__


def _output_base(value, fallback):
    base = Path(value).expanduser() if value else Path(fallback)
    if base.suffix.lower() in {".pdf", ".pptx"}:
        base = base.with_suffix("")
    base.parent.mkdir(parents=True, exist_ok=True)
    return base


def _export(plan, base, output_format):
    files = []
    if output_format in {"pptx", "both"}:
        target = base.with_suffix(".pptx")
        make_pptx(plan, target, plan.get("theme", "Midnight"))
        files.append(target)
    if output_format in {"pdf", "both"}:
        target = base.with_suffix(".pdf")
        make_pdf(plan, target, plan.get("theme", "Midnight"))
        files.append(target)
    return files


def _progress(message):
    print(str(message), flush=True)


def _generate_command(args):
    settings = load_settings()
    theme = args.theme
    plan = generate_plan(
        settings,
        args.topic,
        args.audience,
        args.slides,
        theme,
        args.extra,
        use_web=not args.offline,
        depth=args.depth,
        presentation_type=args.presentation_type,
        document_paths=args.document or [],
        template_id=args.template_id,
        progress=_progress,
    )
    plan["theme"] = theme
    saved = save_project(plan, Path(args.save_project).expanduser() if args.save_project else None)
    print(f"Projeto salvo: {saved}")
    base = _output_base(args.output, clean_name(plan.get("title", args.topic)))
    for path in _export(plan, base, args.format):
        print(f"Arquivo criado: {path}")
    return 0


def _export_command(args):
    project_path = Path(args.project).expanduser()
    plan = load_project(project_path)
    base_default = project_path.with_suffix("")
    base = _output_base(args.output, base_default)
    for path in _export(plan, base, args.format):
        print(f"Arquivo criado: {path}")
    return 0


def _serve_command(args):
    token = args.token or os.environ.get("SLIDEFORGE_API_TOKEN")
    generated = not bool(token)
    token = token or secrets.token_urlsafe(32)
    server = create_server(
        host=args.host,
        port=args.port,
        token=token,
        settings=load_settings(),
    )
    actual_host, actual_port = server.server_address[:2]
    print(f"SlideForge API ouvindo em http://{actual_host}:{actual_port}", flush=True)
    if generated:
        print("Token Bearer gerado para esta execução: " + token, flush=True)
        print("Guarde o token; ele não será salvo em arquivo.", flush=True)
    try:
        server.serve_forever(poll_interval=0.25)
    except KeyboardInterrupt:
        print("\nEncerrando API local...", flush=True)
    finally:
        server.server_close()
    return 0


def build_parser():
    parser = argparse.ArgumentParser(
        prog="slideforge",
        description="Gere apresentações ou exporte projetos SlideForge pelo terminal.",
    )
    parser.add_argument("--version", action="version", version=f"SlideForge {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    generate = commands.add_parser("generate", help="gera uma nova apresentação com IA")
    generate.add_argument("--topic", required=True, help="tema da apresentação")
    generate.add_argument("--audience", default="Público geral")
    generate.add_argument("--slides", type=int, default=10, help="quantidade entre 3 e 24")
    generate.add_argument("--theme", choices=sorted(THEMES), default="Editorial")
    generate.add_argument("--depth", choices=["Equilibrado", "Detalhado", "Aprofundado"], default="Detalhado")
    generate.add_argument("--presentation-type", default="Aula / conteúdo didático")
    generate.add_argument("--extra", default="")
    generate.add_argument("--offline", action="store_true", help="desativa a pesquisa web")
    generate.add_argument("--template-id", default=None)
    generate.add_argument("--document", action="append", default=[], help="documento local; pode ser repetido")
    generate.add_argument("--format", choices=["pptx", "pdf", "both"], default="pptx")
    generate.add_argument("--output", default=None, help="nome-base dos arquivos exportados")
    generate.add_argument("--save-project", default=None, help="caminho opcional para o projeto JSON")
    generate.set_defaults(handler=_generate_command)

    export = commands.add_parser("export", help="exporta um projeto JSON existente")
    export.add_argument("--project", required=True, help="caminho do projeto .json")
    export.add_argument("--format", choices=["pptx", "pdf", "both"], default="pptx")
    export.add_argument("--output", default=None, help="nome-base dos arquivos exportados")
    export.set_defaults(handler=_export_command)

    serve = commands.add_parser("serve", help="inicia a API HTTP local")
    serve.add_argument("--host", default="127.0.0.1", help="endereço de escuta; padrão loopback")
    serve.add_argument("--port", type=int, default=8765)
    serve.add_argument("--token", default=None, help="token Bearer; também aceita SLIDEFORGE_API_TOKEN")
    serve.set_defaults(handler=_serve_command)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return args.handler(args)
    except KeyboardInterrupt:
        print("Operação interrompida.", file=sys.stderr)
        return 130
    except Exception as exc:
        print(f"Erro: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
