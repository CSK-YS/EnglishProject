from flask import Flask, render_template, request, jsonify, redirect
from collections import defaultdict
import os
import random
import time
import threading

app = Flask(__name__)

# 房间永久保存，不会刷新重置
room = {
    "players": {},
    "phase": "lobby",
    "countdown": 0,
    "stage": 0,
    "start_time": 0
}

STAGE_ORDER = ["childhood", "adolescence", "young_adult", "adulthood"]

# 【关键】主页不再清空房间！不然新人进老玩家直接消失
def reset_room():
    global room
    room = {
        "players": {},
        "phase": "lobby",
        "countdown": 0,
        "stage": 0,
        "start_time": 0
    }

# 玩家离开房间接口
@app.route("/pvp/leave")
def pvp_leave():
    name = request.args.get("name")
    if name in room["players"]:
        del room["players"][name]
    return jsonify({"ok": 1})

def game_loop():
    while True:
        try:
            if room["phase"] == "lobby":
                all_ready = True
                for n in room["players"]:
                    if not room["players"][n].get("ready"):
                        all_ready = False
                if len(room["players"]) > 0 and all_ready:
                    room["phase"] = "counting"
                    room["countdown"] = 3
                    room["start_time"] = time.time()

            elif room["phase"] == "counting":
                if time.time() - room["start_time"] >= 1:
                    room["countdown"] -= 1
                    room["start_time"] = time.time()
                    if room["countdown"] <= 0:
                        room["phase"] = "playing"
                        room["stage"] = 0
                        room["start_time"] = time.time()

            elif room["phase"] == "playing":
                if time.time() - room["start_time"] >= 10:
                    room["phase"] = "stage_result"
                    room["start_time"] = time.time()

            elif room["phase"] == "stage_result":
                if time.time() - room["start_time"] >= 10:
                    room["stage"] += 1
                    if room["stage"] >= len(STAGE_ORDER):
                        room["phase"] = "final_ranking"
                    else:
                        room["phase"] = "playing"
                        room["start_time"] = time.time()
        except:
            pass
        time.sleep(0.2)

def load_scenarios():
    scenarios = []
    try:
        with open(os.path.join(app.root_path, "templates", "data.txt"), "r", encoding="utf-8") as f:
            lines = [l.strip() for l in f if l.strip()]
        for line in lines:
            arr = line.split("|")
            if len(arr) < 7:
                continue
            stage, zh_n, en_n, zh_d, en_d, zh_m, en_m = arr[:7]
            zh_c, en_c, i = [], [], 7
            while i < len(arr)-2:
                zt, et, ef = arr[i], arr[i+1], arr[i+2]
                i += 3
                eff = {}
                for kv in ef.split(","):
                    if ":" in kv:
                        k, v = kv.split(":", 1)
                        try:
                            eff[k] = int(v)
                        except:
                            pass
                zh_c.append({"text": zt, "eff": eff})
                en_c.append({"text": et, "eff": eff})
            scenarios.append({
                "stage": stage,
                "zh": {"desc": zh_d, "mother": zh_m, "choices": zh_c},
                "en": {"desc": en_d, "mother": en_m, "choices": en_c}
            })
    except:
        pass
    return scenarios

def save_to_txt(data):
    def safe(s):
        return str(s).replace("|", " ").strip()

    zh_title = safe(data['zh_title'])
    en_title = safe(data['en_title'])
    zh_desc = safe(data['zh_desc'])
    en_desc = safe(data['en_desc'])
    zh_mother = safe(data['zh_mother'])
    en_mother = safe(data['en_mother'])
    line = f"{data['stage']}|{zh_title}|{en_title}|{zh_desc}|{en_desc}|{zh_mother}|{en_mother}"
    for opt in data['options']:
        parts = []
        aff = opt['aff']
        res = opt['res']
        fear = opt['fear']
        und = opt['und']
        brk = opt['brk']
        if aff != '0':
            parts.append(f"affection:{aff}")
        if res != '0':
            parts.append(f"respect:{res}")
        if fear != '0':
            parts.append(f"fear:{fear}")
        if und != '0':
            parts.append(f"understanding:{und}")
        if brk != '0':
            parts.append(f"breakthrough:{brk}")
        eff_str = ",".join(parts)
        zh_opt = safe(opt['zh'])
        en_opt = safe(opt['en'])
        line += f"|{zh_opt}|{en_opt}|{eff_str}"
    try:
        with open("templates/data.txt", "a", encoding="utf-8") as f:
            f.write("\n" + line)
    except:
        pass

def save_score(name, aff, res, fear, und, brk):
    path = "templates/rank.txt"
    try:
        aff = int(aff)
        res = int(res)
        fear = int(fear)
        und = int(und)
        brk = int(brk)
    except:
        return

    line = f"{name}|{aff}|{res}|{fear}|{und}|{brk}"
    try:
        with open(path, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except:
        pass

def get_best_records():
    path = "templates/rank.txt"
    if not os.path.exists(path):
        return []

    users = defaultdict(lambda: {
        "affection": 0,
        "respect": 0,
        "fear": 999,
        "understanding": 0,
        "breakthrough": 0
    })

    try:
        with open(path, "r", encoding="utf-8") as f:
            lines = f.readlines()

        for line in lines[1:]:
            line = line.strip()
            if not line:
                continue
            parts = line.split("|")
            if len(parts) < 6:
                continue

            name = parts[0].strip()
            try:
                aff = int(parts[1])
                res = int(parts[2])
                fear = int(parts[3])
                und = int(parts[4])
                brk = int(parts[5])
            except:
                continue

            u = users[name]
            if aff > u["affection"]:
                u["affection"] = aff
            if res > u["respect"]:
                u["respect"] = res
            if fear < u["fear"]:
                u["fear"] = fear
            if und > u["understanding"]:
                u["understanding"] = und
            if brk > u["breakthrough"]:
                u["breakthrough"] = brk
    except:
        return []

    result = []
    for name, v in users.items():
        if not name:
            continue
        result.append({
            "name": name,
            "aff": v["affection"],
            "res": v["respect"],
            "fear": v["fear"],
            "und": v["understanding"],
            "brk": v["breakthrough"]
        })
    return result

def get_rankings():
    data = get_best_records()
    r_aff = sorted(data, key=lambda x: -x["aff"])
    r_res = sorted(data, key=lambda x: -x["res"])
    r_fear = sorted(data, key=lambda x: x["fear"])
    r_und = sorted(data, key=lambda x: -x["und"])
    r_brk = sorted(data, key=lambda x: -x["brk"])
    return {
        "aff": r_aff,
        "res": r_res,
        "fear": r_fear,
        "und": r_und,
        "brk": r_brk
    }

# 【重中之重】首页**不再清空房间**！！！
@app.route("/")
def main():
    # reset_room() 删掉！！！
    return render_template("main.html")

@app.route("/game")
def game():
    return render_template("index.html", scenarios=load_scenarios(), name=request.args.get("name"))

@app.route("/save-score")
def save_score_route():
    name = request.args.get("name", "")
    aff = request.args.get("affection", 0)
    res = request.args.get("respect", 0)
    fear = request.args.get("fear", 0)
    und = request.args.get("understanding", 0)
    brk = request.args.get("breakthrough", 0)
    if name:
        save_score(name, aff, res, fear, und, brk)
    return "", 204

@app.route("/add", methods=["GET", "POST"])
def add():
    if request.method == "POST":
        stage = request.form.get("stage")
        zh_title = request.form.get("zh_title")
        en_title = request.form.get("en_title")
        zh_desc = request.form.get("zh_desc")
        en_desc = request.form.get("en_desc")
        zh_mother = request.form.get("zh_mother")
        en_mother = request.form.get("en_desc")
        zh_opts = request.form.getlist("zh_opt[]")
        en_opts = request.form.getlist("en_opt[]")
        affs = request.form.getlist("aff[]")
        ress = request.form.getlist("res[]")
        fears = request.form.getlist("fear[]")
        unds = request.form.getlist("und[]")
        brks = request.form.getlist("brk[]")

        if not all([stage, zh_title, en_title, zh_desc, en_desc, zh_mother, en_mother]):
            return render_template("data.html", error="请填写完整所有内容（中英文都要填）")
        if len(zh_opts) < 2:
            return render_template("data.html", error="至少填写2个选项")

        options = []
        for z, e, a, r, f, u, b in zip(zh_opts, en_opts, affs, ress, fears, unds, brks):
            options.append({
                "zh": z.strip(), "en": e.strip(),
                "aff": a.strip(), "res": r.strip(), "fear": f.strip(),
                "und": u.strip(), "brk": b.strip()
            })

        save_to_txt({
            "stage": stage, "zh_title": zh_title, "en_title": en_title,
            "zh_desc": zh_desc, "en_desc": en_desc,
            "zh_mother": zh_mother, "en_mother": en_mother,
            "options": options
        })
        return redirect("/")
    return render_template("data.html")

@app.route("/rank")
def rank():
    ranks = get_rankings()
    return render_template("rank.html", ranks=ranks)

@app.route("/pvp")
def pvp():
    name = request.args.get("name")
    # 新人加入不覆盖老玩家！
    if name and name not in room["players"]:
        room["players"][name] = {
            "affection": 30, "respect": 40, "fear": 60,
            "understanding": 20, "breakthrough": 0,
            "answered": 0,
            "ready": False
        }
    return render_template("pvp.html", scenarios=load_scenarios(), name=name)

@app.route("/pvp/ready")
def pvp_ready():
    name = request.args.get("name")
    if name in room["players"]:
        room["players"][name]["ready"] = True
    return jsonify({"ok": 1})

@app.route("/pvp/choose")
def pvp_choose():
    name = request.args.get("name")
    aff = int(request.args.get("aff", 0))
    res = int(request.args.get("res", 0))
    fear = int(request.args.get("fear", 0))
    und = int(request.args.get("und", 0))
    brk = int(request.args.get("brk", 0))
    if name in room["players"]:
        p = room["players"][name]
        p["affection"] += aff
        p["respect"] += res
        p["fear"] += fear
        p["understanding"] += und
        p["breakthrough"] += brk
        p["answered"] += 1
    return jsonify({"ok": 1})

@app.route("/pvp/sync")
def pvp_sync():
    return jsonify(room)

if __name__ == "__main__":
    threading.Thread(target=game_loop, daemon=True).start()
    app.run(host="0.0.0.0", port=8080, debug=True)