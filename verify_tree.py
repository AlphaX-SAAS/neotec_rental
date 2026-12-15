#!/usr/bin/env python3
"""Structural guard for neotec_rental. Run from the repo root: python3 verify_tree.py"""

import ast
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
APP = os.path.join(ROOT, "neotec_rental")
MOD = os.path.join(APP, "neotec_rental")
MODULE = "Neotec Rental"
errors = []


def err(msg):
	errors.append(msg)


def scrub(s):
	return s.lower().replace(" ", "_").replace("-", "_")


def py_defs(path):
	tree = ast.parse(open(path, encoding="utf-8").read(), path)
	return {n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.ClassDef))}


def resolve(dotted):
	parts = dotted.split(".")
	mod, fn = parts[:-1], parts[-1]
	path = os.path.join(ROOT, *mod) + ".py"
	if not os.path.exists(path):
		return False
	return fn in py_defs(path)


# 1. Every python file compiles
for dp, _, files in os.walk(ROOT):
	for f in files:
		if f.endswith(".py"):
			p = os.path.join(dp, f)
			try:
				compile(open(p, encoding="utf-8").read(), p, "exec")
			except SyntaxError as e:
				err(f"syntax: {p}: {e}")
		if f.endswith(".json"):
			p = os.path.join(dp, f)
			try:
				json.load(open(p, encoding="utf-8"))
			except Exception as e:
				err(f"json: {p}: {e}")

# 2. Package markers
for dp, dirs, files in os.walk(APP):
	if any(x in dp for x in ("public", "translations", "locale", "__pycache__")):
		continue
	if "__init__.py" not in files:
		err(f"missing __init__.py in {dp}")

# 3. DocTypes
doctypes = set()
dt_root = os.path.join(MOD, "doctype")
for d in sorted(os.listdir(dt_root)):
	folder = os.path.join(dt_root, d)
	if not os.path.isdir(folder) or d.startswith("__"):
		continue
	j = os.path.join(folder, d + ".json")
	p = os.path.join(folder, d + ".py")
	if not os.path.exists(j) or not os.path.exists(p):
		err(f"doctype {d}: json/py missing")
		continue
	doc = json.load(open(j))
	doctypes.add(doc["name"])
	if scrub(doc["name"]) != d:
		err(f"doctype folder {d} != {doc['name']}")
	if doc.get("module") != MODULE:
		err(f"doctype {d}: module {doc.get('module')}")
	cls = doc["name"].replace(" ", "")
	if cls not in py_defs(p):
		err(f"doctype {d}: class {cls} missing")
	names = [f["fieldname"] for f in doc["fields"]]
	if len(names) != len(set(names)):
		err(f"doctype {d}: duplicate fieldnames")
	if doc.get("field_order") != names:
		err(f"doctype {d}: field_order mismatch")
	if doc.get("is_submittable") and "amended_from" not in names:
		err(f"doctype {d}: submittable without amended_from")
	for f in doc["fields"]:
		if f["fieldtype"] in ("Link", "Table") and not f.get("options"):
			err(f"doctype {d}.{f['fieldname']}: {f['fieldtype']} without options")

# 4. Link targets inside the app exist
for d in os.listdir(dt_root):
	j = os.path.join(dt_root, d, d + ".json")
	if os.path.exists(j):
		for f in json.load(open(j))["fields"]:
			if f["fieldtype"] == "Table" and f["options"] not in doctypes:
				err(f"{d}.{f['fieldname']}: child {f['options']} not in app")
			if f["fieldtype"] == "Link" and f["options"].startswith("Rental ") and f["options"] not in doctypes:
				err(f"{d}.{f['fieldname']}: link {f['options']} not in app")

# 5. Hooks resolve
hooks_src = open(os.path.join(APP, "hooks.py"), encoding="utf-8").read()
for dotted in set(re.findall(r'"(neotec_rental\.[a-z_\.]+)"', hooks_src)):
	if not resolve(dotted):
		err(f"hooks: {dotted} does not resolve")

# 6. Whitelisted methods referenced from JS exist
for dp, _, files in os.walk(APP):
	for f in files:
		if f.endswith(".js"):
			src = open(os.path.join(dp, f), encoding="utf-8").read()
			for dotted in set(re.findall(r'"(neotec_rental\.[a-z_\.]+\.[a-z_]+)"', src)):
				if not resolve(dotted):
					err(f"{f}: {dotted} does not resolve")
			for m in set(re.findall(r'NR_API \+ "([a-z_]+)"', src)):
				if not resolve("neotec_rental.api." + m):
					err(f"{f}: api.{m} missing")
			for m in set(re.findall(r"neotec_rental\.engine\.deposits\.\$\{mode\}_deposit", src)):
				for v in ("collect", "refund"):
					if not resolve(f"neotec_rental.engine.deposits.{v}_deposit"):
						err(f"{f}: deposits.{v}_deposit missing")

# 7. Reports
rep_root = os.path.join(MOD, "report")
for d in os.listdir(rep_root):
	folder = os.path.join(rep_root, d)
	if os.path.isdir(folder) and not d.startswith("__"):
		for ext in ("json", "py", "js"):
			if not os.path.exists(os.path.join(folder, f"{d}.{ext}")):
				err(f"report {d}: {ext} missing")
		if "execute" not in py_defs(os.path.join(folder, d + ".py")):
			err(f"report {d}: execute() missing")

# 8. Workspace references
ws = json.load(open(os.path.join(MOD, "workspace", "neotec_rental", "neotec_rental.json")))
cards = {json.load(open(os.path.join(MOD, "number_card", c, c + ".json")))["name"]
		 for c in os.listdir(os.path.join(MOD, "number_card")) if not c.startswith("__")}
for nc in ws["number_cards"]:
	if nc["number_card_name"] not in cards:
		err(f"workspace number card {nc['number_card_name']} missing")
reports = {json.load(open(os.path.join(rep_root, r, r + ".json")))["name"] for r in os.listdir(rep_root) if not r.startswith("__")}
for l in ws["links"]:
	if l["type"] == "Link" and l["link_type"] == "Report" and l["link_to"] not in reports:
		err(f"workspace report {l['link_to']} missing")

# 9. Brand hygiene: Neotec brand only. Foreign vendor/brand tokens are checked by hash so the
#    guard itself never spells them.
import hashlib

BANNED = {"aa6ad4f978ac758c", "4722683d80ce5c73"}
token = re.compile(r"[a-z]{4,12}")
for dp, _, files in os.walk(ROOT):
	for f in files:
		if f.endswith((".py", ".js", ".json", ".md", ".txt", ".css", ".csv", ".po", ".toml", ".svg", ".html")):
			p = os.path.join(dp, f)
			words = set(token.findall(open(p, encoding="utf-8", errors="ignore").read().lower()))
			if any(hashlib.sha256(w.encode()).hexdigest()[:16] in BANNED for w in words):
				err(f"brand: foreign name in {p}")
if "support@neotec.ai" not in hooks_src:
	err("hooks: app_email must be support@neotec.ai")

if errors:
	print("\n".join("FAIL " + e for e in errors))
	sys.exit(1)
print(f"verify_tree OK - {len(doctypes)} doctypes, {len(reports)} reports, {len(cards)} number cards")
