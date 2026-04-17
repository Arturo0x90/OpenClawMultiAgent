import argparse
from dotenv import load_dotenv

load_dotenv()

from app import create_app

parser = argparse.ArgumentParser(description="API de orquestacion multi-agente v2")
parser.add_argument("port", type=int, help="Puerto en el que escucha el servidor")
parser.add_argument("--host", default="0.0.0.0", help="Host de escucha (default: 0.0.0.0)")
parser.add_argument("--debug", action="store_true", help="Activar modo debug de Flask")
args = parser.parse_args()

app = create_app()
app.run(host=args.host, port=args.port, debug=args.debug)
