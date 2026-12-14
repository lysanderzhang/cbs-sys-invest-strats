import pandas as pd
r = pd.read_csv("out/fit_table.csv")
fs_order = ["ex-ante (t)", "ex-post t+1..t+5", "ex-post t+1 only", "ex-post t+2..t+5", "combined ex-ante + t+1..t+5",
            "placebo past t-4..t", "placebo future t+6..t+10", "|ex-post| t+1..t+5", "combined ex-ante + |t+1..t+5|", "|placebo past| t-4..t", "|placebo future| t+6..t+10", "ex-ante at t-1", "ex-ante at t+1 (lead)"]
for t in r.target.unique():
    g = r[r.target == t]
    m = g.metric.iloc[0]
    extra = " | Val acc (lin / tree; base)" if m == "AUC" else ""
    print(f"\n**{t}** ({m}; n design fit {g.n_train.iloc[0]}, n validation {g.n_val.iloc[0]})\n")
    print(f"| Feature set | Design IS (lin / tree) | Design TS-CV mean (lin / tree) | Design TS-CV min (lin / tree) | Validation OOS (lin / tree){extra} |")
    print("| --- | --- | --- | --- | ---" + (" | ---" if m == "AUC" else "") + " |")
    for fs in fs_order:
        a = g[(g.features == fs) & (g.model == "linear")].iloc[0]; b = g[(g.features == fs) & (g.model == "tree")].iloc[0]
        row = f"| {fs} | {a.design_IS:.3f} / {b.design_IS:.3f} | {a.designCV_mean:.3f} / {b.designCV_mean:.3f} | {a.designCV_min:.3f} / {b.designCV_min:.3f} | {a.validation_OOS:.3f} / {b.validation_OOS:.3f}"
        if m == "AUC":
            row += f" | {a.val_acc:.3f} / {b.val_acc:.3f}; {a.val_base_acc:.3f}"
        print(row + " |")
