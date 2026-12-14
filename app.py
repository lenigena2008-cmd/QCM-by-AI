import html, json, os, re, socket, subprocess, sys, threading, time, urllib.request, webbrowser
import tkinter as tk
from tkinter import filedialog, ttk
from pathlib import Path
from pypdf import PdfReader

MODEL = "Qwen_Qwen3.5-4B-Q4_K_M.gguf"
URL = "https://huggingface.co/bartowski/Qwen_Qwen3.5-4B-GGUF/resolve/main/" + MODEL
DATA = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "QCM-IA"
RES = Path(getattr(sys, "_MEIPASS", Path(__file__).parent))
EXE = Path(sys.executable if getattr(sys, "frozen", False) else __file__).parent


def parse(text):
    """Questions numérotées « 1. », choix « A. »."""
    qs, cur = [], None
    for line in text.splitlines():
        s = line.strip()
        if not s or s.isdigit() or set(s) <= {"_"}:
            continue
        if s in ("Nom", "NOMA"):
            break
        m = re.match(r"(\d+)\.\s+(.*)", s)
        if m and int(m[1]) == len(qs) + 1:
            cur = {"q": m[2], "c": []}
            qs.append(cur)
            continue
        if not cur:
            continue
        m = re.match(r"([A-H])[.)]\s+(.*)", s)
        if m and m[1] == "ABCDEFGH"[len(cur["c"]) % 8]:
            cur["c"].append(m[2])
        elif cur["c"]:
            cur["c"][-1] += " " + s
        else:
            cur["q"] += " " + s
    return [q for q in qs if len(q["c"]) >= 2]


def download(status):
    DATA.mkdir(parents=True, exist_ok=True)
    path = DATA / MODEL
    if path.exists():
        return path
    part = path.with_suffix(".part")
    def hook(n, size, total):
        if n % 200 == 0:
            status(f"Téléchargement du modèle (une seule fois) : {min(100, n*size*100//total)} %")
    urllib.request.urlretrieve(URL, part, hook)
    part.rename(path)
    return path


def start_server(model):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    log = open(DATA / "serveur.log", "w")
    proc = subprocess.Popen(
        [str(EXE / "llama" / "llama-server.exe"), "-m", str(model), "--port", str(port),
         "--host", "127.0.0.1", "-c", "4096", "--jinja"],
        stdout=log, stderr=log, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    base = f"http://127.0.0.1:{port}"
    for _ in range(600):
        if proc.poll() is not None:
            break
        try:
            urllib.request.urlopen(base + "/health", timeout=2)
            return proc, base
        except OSError:
            time.sleep(1)
    proc.kill()
    raise RuntimeError(f"Le modèle n'a pas démarré. Voir {DATA / 'serveur.log'}")


def ask(base, q):
    letters = "ABCDEFGH"[:len(q["c"])]
    prompt = ("Tu corriges un QCM universitaire. Il y a au moins une bonne réponse, parfois plusieurs. "
              "Examine chaque proposition une par une. Lis bien si on demande ce qui est vrai ou faux.\n\n"
              + q["q"] + "\n" + "\n".join(f"{l}. {c}" for l, c in zip(letters, q["c"])))
    schema = {"type": "object", "required": ["explication", "bonnes"], "properties": {
        "explication": {"type": "string", "maxLength": 600},
        "bonnes": {"type": "array", "minItems": 1, "items": {"enum": list(letters)}}}}
    body = {"messages": [{"role": "user", "content": prompt}], "temperature": 0.1, "max_tokens": 700,
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_object", "schema": schema}}
    req = urllib.request.Request(base + "/v1/chat/completions", json.dumps(body).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        out = json.loads(json.load(r)["choices"][0]["message"]["content"])
    return "".join(sorted(set(out["bonnes"]))), out["explication"]


def generate(pdf, status):
    qs = parse("\n".join(p.extract_text() or "" for p in PdfReader(pdf).pages))
    if not qs:
        raise RuntimeError("Aucune question trouvée (format attendu : « 1. » puis « A. », PDF non scanné).")
    proc, base = None, None
    try:
        model = download(status)
        status("Chargement du modèle…")
        proc, base = start_server(model)
        rows = []
        for i, q in enumerate(qs):
            status(f"Question {i+1}/{len(qs)}…")
            try:
                good, why, doubt = *ask(base, q), 0
            except Exception:
                good, why, doubt = "", "L'IA n'a pas pu corriger cette question.", 1
            rows.append([html.escape(q["q"]), [html.escape(c) for c in q["c"]], good, html.escape(why), doubt])
    finally:
        if proc:
            proc.kill()
    page = (RES / "template.html").read_text(encoding="utf-8")
    page = page.replace("__TITLE__", html.escape(Path(pdf).stem))
    page = page.replace("__DATA__", json.dumps(rows, ensure_ascii=False))
    out = Path(pdf).with_name(Path(pdf).stem + "-qcm.html")
    out.write_text(page, encoding="utf-8")
    return out


def main():
    root = tk.Tk()
    root.title("QCM IA")
    root.geometry("460x170")
    text = tk.StringVar(value="Choisis un questionnaire en PDF.")

    def status(s):
        root.after(0, text.set, s)

    def work(pdf):
        try:
            out = generate(pdf, status)
            webbrowser.open(out.resolve().as_uri())
            status(f"Terminé : {out.name}")
        except Exception as e:
            status(f"Erreur : {e}")
        root.after(0, lambda: button.config(state="normal"))

    def choose():
        pdf = filedialog.askopenfilename(filetypes=[("PDF", "*.pdf")])
        if pdf:
            button.config(state="disabled")
            threading.Thread(target=work, args=(pdf,), daemon=False).start()

    button = ttk.Button(root, text="Ouvrir un PDF", command=choose)
    button.pack(pady=25)
    ttk.Label(root, textvariable=text, wraplength=430).pack()
    root.mainloop()


if __name__ == "__main__":
    main()
