import math

def dist(ax, ay, bx, by):
    return ((ax - bx)**2 + (ay - by)**2)**0.5


class Agent:
    def __init__(self, agent_id, world_bounds, speed, seed):
        self.id = agent_id
        self.speed = speed

        # ---------- Leader election ----------
        self.term = 0
        self.is_leader = (agent_id == 0)
        self.last_leader_seen = 0.0
        self.last_role_sent = -999.0

        # ---------- Task allocation ----------
        self.current_task = None
        self.task_owner = {}
        self.last_claim_sent = -999.0

    def step(self, t, dt, self_state, tasks_visible, inbox):
        visible_ids = {ti["id"] for ti in tasks_visible}

        # ---------- PROCESS INBOX ----------
        for m in inbox:
            msg = m["msg"]
            if not isinstance(msg, dict):
                continue

            if msg.get("type") == "role" and msg.get("role") == "leader":
                if msg["term"] >= self.term:
                    self.term = msg["term"]
                    self.is_leader = (msg["agent"] == self.id)
                    self.last_leader_seen = t

            if msg.get("type") == "claim":
                tid = msg["task_id"]
                agent = msg["agent"]
                prev = self.task_owner.get(tid)
                if prev is None or agent < prev:
                    self.task_owner[tid] = agent
                    if self.current_task == tid and agent != self.id:
                        self.current_task = None

        # ---------- LEADER FAILURE ----------
        if not self.is_leader and (t - self.last_leader_seen) > 3.0:
            self.term += 1
            self.is_leader = True

        # ---------- TASK SELECTION ----------
        if self.current_task not in visible_ids:
            self.current_task = None

        if self.current_task is None:
            best = None
            best_d = 1e9
            for ti in tasks_visible:
                tid = ti["id"]
                owner = self.task_owner.get(tid)
                if owner is not None and owner != self.id:
                    continue
                d = dist(self_state["x"], self_state["y"], ti["x"], ti["y"])
                if d < best_d:
                    best_d = d
                    best = tid
            self.current_task = best

        outbox = []

        # ---------- CLAIM ----------
        if self.current_task is not None and (t - self.last_claim_sent) >= 3.0:
            outbox.append({
                "type": "claim",
                "agent": self.id,
                "task_id": self.current_task
            })
            self.last_claim_sent = t

        # ---------- LEADER BEACON ----------
        if self.is_leader and (t - self.last_role_sent) >= 1.0:
            outbox.append({
                "type": "role",
                "role": "leader",
                "agent": self.id,
                "term": self.term
            })
            self.last_role_sent = t

        # ---------- MOVEMENT (CAP-AWARE BEHAVIOR) ----------
        vx = vy = 0.0
        if self.current_task is not None:
            for ti in tasks_visible:
                if ti["id"] == self.current_task:
                    dx = ti["x"] - self_state["x"]
                    dy = ti["y"] - self_state["y"]
                    L = math.sqrt(dx*dx + dy*dy) + 1e-9

                    # 🔥 KEY CHANGE: linger on capability tasks
                    slow_factor = 0.4 if ti.get("cap") is not None else 1.0

                    vx = (dx / L) * self.speed * slow_factor
                    vy = (dy / L) * self.speed * slow_factor
                    break

        return {"vx": vx, "vy": vy}, outbox
