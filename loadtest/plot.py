from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

LIMIT_MS, LIMIT_ERR = 2000, 1.0
STEPS = [10, 25, 50, 100, 150, 200, 300, 400]

df = pd.read_csv("loadtest/results/stress_stats_history.csv", na_values="N/A")
df = df[df["Name"] == "Aggregated"].dropna(subset=["95%"]).reset_index(drop=True)
df = df.loc[: df[df["User Count"] > 0].index[-1]]  # без хвоста после остановки
rise = df.loc[: df[df["User Count"] == df["User Count"].max()].index[-1]]  # без восстановления
rise = rise[rise["User Count"].isin(STEPS)]  # без промежуточных точек разгона
rise = rise[rise.groupby("User Count").cumcount() >= 15]  # первые 15 с ступени не считаем

table = rise.groupby("User Count")[["50%", "95%", "Requests/s", "Failures/s"]].mean()
table["Errors %"] = (100 * table["Failures/s"] / table["Requests/s"]).fillna(0)
print(table.round(2).to_string())

bad = table[(table["95%"] > LIMIT_MS) | (table["Errors %"] > LIMIT_ERR)]
point = bad.index[0] if len(bad) else None
print("Точка деградации (пользователей):", point or "не достигнута")

Path("img/load").mkdir(parents=True, exist_ok=True)
fig, axes = plt.subplots(3, 1, figsize=(9, 10), sharex=True)
axes[0].plot(table.index, table["50%"], marker="o", label="медиана")
axes[0].plot(table.index, table["95%"], marker="o", label="p95")
axes[0].axhline(LIMIT_MS, color="red", linestyle="--", label="порог")
axes[0].set_ylabel("Время ответа, мс")
axes[1].plot(table.index, table["Requests/s"], marker="o")
axes[1].set_ylabel("Запросов/с")
axes[2].plot(table.index, table["Errors %"], marker="o")
axes[2].set_ylabel("Ошибки, %")
axes[2].set_xlabel("Пользователей")
for ax in axes:
    ax.grid(True)
    if point:
        ax.axvline(point, color="gray", linestyle=":")
axes[0].legend()
fig.tight_layout()
fig.savefig("img/load/stress_users.png", dpi=150)

seconds = df["Timestamp"] - df["Timestamp"].iloc[0]
fig, (top, bottom) = plt.subplots(2, 1, figsize=(9, 6), sharex=True)
top.plot(seconds, df["User Count"])
top.set_ylabel("Пользователей")
bottom.plot(seconds, df["95%"])
bottom.set_ylabel("p95, мс")
bottom.set_xlabel("Секунды")
fig.tight_layout()
fig.savefig("img/load/stress_time.png", dpi=150)
