import json
import sqlite3
from contextlib import closing
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)


Coord = Annotated[float, Field(ge=-1000, le=1000)]
Length = Annotated[float, Field(ge=0.1, le=100)]
Name = Annotated[str, Field(pattern=r"^[\w .\-]{1,40}$")]


class Mark(Strict):
    kind: Literal["marker", "boundary", "exclusion", "close", "home"]
    pose: list[Coord] = Field(min_length=3, max_length=3)
    time: float


class Map(Strict):
    version: Literal[1]
    units: Literal["m"]
    source: Literal["demo", "manual"]
    name: Name
    width: Length
    height: Length
    marks: list[Mark] = Field(max_length=100)
    revision: int = Field(ge=0)
    time: float


class Store:
    def __init__(self, path):
        self.path = path
        with closing(sqlite3.connect(path)) as db:
            db.executescript("""
            CREATE TABLE IF NOT EXISTS maps(rev INTEGER PRIMARY KEY, body TEXT);
            CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,body TEXT);
            CREATE TABLE IF NOT EXISTS scenarios(name TEXT PRIMARY KEY,body TEXT,active INTEGER);
            CREATE TABLE IF NOT EXISTS robots(name TEXT PRIMARY KEY,body TEXT);
            CREATE TABLE IF NOT EXISTS missions(name TEXT PRIMARY KEY,body TEXT);
            """)

    def missions(self):
        with closing(sqlite3.connect(self.path)) as db:
            return dict(db.execute("SELECT name,body FROM missions ORDER BY name"))

    def save_mission(self, name, body):
        with closing(sqlite3.connect(self.path, timeout=0.15)) as db, db:
            db.execute("INSERT OR REPLACE INTO missions VALUES(?,?)", (name, body))

    def library(self):
        with closing(sqlite3.connect(self.path)) as db:
            scenes = list(db.execute("SELECT name,body,active FROM scenarios"))
            robots = dict(db.execute("SELECT name,body FROM robots"))
            return scenes, robots

    def configure(self, scene, save_profile):
        with closing(sqlite3.connect(self.path, timeout=0.15)) as db, db:
            db.execute("UPDATE scenarios SET active=0 WHERE active=1")
            db.execute(
                "INSERT OR REPLACE INTO scenarios VALUES(?,?,1)",
                (scene.name, scene.model_dump_json()),
            )
            if save_profile:
                db.execute(
                    "INSERT OR REPLACE INTO robots VALUES(?,?)",
                    (scene.robot.name, scene.robot.model_dump_json()),
                )

    def load(self):
        with closing(sqlite3.connect(self.path)) as db:
            maps = {
                m["name"]: m
                for (body,) in db.execute("""
                    SELECT body FROM maps
                    WHERE rev IN (SELECT MAX(rev) FROM maps GROUP BY json_extract(body,'$.name'))
                    ORDER BY rev
                """)
                if (m := json.loads(body))
            }
            events = [
                json.loads(row[0])
                for row in db.execute(
                    "SELECT body FROM events ORDER BY rowid DESC LIMIT 50"
                )
            ]
            return maps, events

    def write(self, kind, data):
        with closing(sqlite3.connect(self.path, timeout=0.15)) as db, db:
            if kind == "event":
                return db.execute(
                    "INSERT OR IGNORE INTO events VALUES(?,?)",
                    (data["id"], json.dumps(data)),
                ).rowcount
            rev = db.execute("INSERT INTO maps(body) VALUES(NULL)").lastrowid
            data["revision"] = rev
            db.execute("UPDATE maps SET body=? WHERE rev=?", (json.dumps(data), rev))
            return rev
