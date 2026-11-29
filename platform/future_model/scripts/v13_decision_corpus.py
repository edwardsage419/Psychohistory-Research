"""Original author-constructed templates. No external utterances or model output."""
import random
from unicodedata import normalize

# Each structure occurs in exactly one split. {a} is the subject or scene,
# {m} the described quantity, and {q} is replaced with an exact surface span.
TRAIN = {
    "none": ("{a}拟定的{m}是{q}吗？", "据说{a}的{m}至少{q}，真假未定",
             "别把{a}的{m}当作{q}", "“{a}{m}不能超过{q}”只是转述",
             "不能断定{a}的{m}有{q}", "{a}的{m}会不会达到{q}？"),
    "measurement": ("{a}的{m}为{q}", "已测得{a}的{m}是{q}", "{a}的{m}登记为{q}",
                    "实测{a}的{m}为{q}", "{a}的{m}刚好是{q}", "{a}实际的{m}有{q}"),
    "upper_inclusive": ("{a}的{m}不超过{q}", "{a}的{m}最多{q}", "{a}的{m}上限就是{q}",
                        "{a}的{m}不能高过{q}", "{a}的{m}不得超过{q}", "{a}的{m}允许到{q}为止"),
    "upper_strict": ("{a}的{m}必须低于{q}", "{a}的{m}务必少于{q}", "{a}的{m}应严格小于{q}",
                     "{a}的{m}必须不到{q}", "{a}的{m}得比{q}还少", "{a}的{m}以低于{q}为准"),
    "lower_inclusive": ("{a}的{m}至少{q}", "{a}的{m}不低于{q}", "{a}的{m}最少{q}",
                        "{a}的{m}不得小于{q}", "{a}的{m}不能少过{q}", "{a}的{m}下限取{q}"),
    "lower_strict": ("{a}的{m}必须高于{q}", "{a}的{m}得大于{q}", "{a}的{m}务必多于{q}",
                     "{a}的{m}应严格超过{q}", "{a}的{m}必须比{q}还多", "{a}的{m}以高于{q}为准"),
    "preference": ("我偏好{a}的{m}为{q}", "{a}的{m}最好{q}", "{a}的{m}尽量做到{q}",
                   "{a}的{m}如果是{q}就更好", "{a}的{m}能取{q}比较理想", "希望{a}的{m}保持在{q}"),
    "revision": ("把{a}的{m}改成{q}", "更正{a}的{m}为{q}", "之前的{a}{m}要改为{q}",
                 "{a}的{m}其实应改成{q}", "重新把{a}的{m}定为{q}", "{a}的{m}换成{q}"),
}
DEV = {
    "none": ("{a}的{m}若要{q}该找谁？", "传闻中的{q}不是{a}的{m}定值",
             "他问过“{a}的{m}至少{q}？”", "{a}的{m}尚未核对是否有{q}"),
    "measurement": ("{q}是实测的{a}{m}", "按记录{a}的{m}恰为{q}",
                    "{a}实录的{m}是{q}", "{a}核对后的{m}确为{q}"),
    "upper_inclusive": ("{q}就是{a}{m}的上限", "{a}的{m}最高可到{q}",
                        "{a}的{m}以{q}为封顶", "{a}可以接受的{m}至多有{q}"),
    "upper_strict": ("{q}及以上的{a}{m}都不行", "{a}的{m}非得低于{q}才行",
                     "{a}的{m}一定得小于{q}", "{a}的{m}不能达到{q}"),
    "lower_inclusive": ("{q}是{a}{m}的下限", "{a}的{m}少于{q}不行",
                        "{a}的{m}最低也得有{q}", "{a}需要不少于{q}的{m}"),
    "lower_strict": ("{q}及以下的{a}{m}不收", "{a}的{m}得超过{q}才行",
                     "{a}的{m}需要比{q}更高", "{a}的{m}必须超出{q}"),
    "preference": ("{q}是我偏好的{a}{m}", "就{a}而言更想要{q}的{m}",
                   "{a}的理想{m}是{q}", "{a}的{m}若能有{q}更合意"),
    "revision": ("{q}是修正后的{a}{m}", "{a}的{m}以更新后的{q}为准",
                 "{a}的旧{m}作废并替换成{q}", "{a}的{m}重新调整到了{q}"),
}
# Independent fictional worlds. Units recur by design while neither assets,
# metrics, rendering templates nor worlds are shared across partitions.
TRAIN_WORLDS = {
    "metro": (("线路松", "通勤", "分钟"), ("线路桐", "换乘", "小时"), ("站点竹", "票价", "元")),
    "studio": (("画室柏", "布料长度", "米"), ("工作台柳", "绘制耗时", "分钟"), ("工坊槐", "总价", "欧元")),
    "parcel": (("箱子青", "包裹重量", "公斤"), ("车线橙", "运输距离", "公里"), ("仓位灰", "垫片数", "个")),
    "learn": (("课表晨", "学习时间", "分钟"), ("书单夜", "笔记数", "个"), ("书社夕", "预算", "元")),
    "housing": (("方案甲", "租金", "元"), ("方案乙", "步行", "分钟"), ("方案丙", "出勤", "次")),
    "exhibit": (("展台赤", "展位费", "美元"), ("布景紫", "周转时长", "小时"), ("展厅靛", "开放时长", "分钟")),
}
DEV_WORLDS = {
    "garden": (("苗圃", "灌溉延时", "分钟"), ("暖棚", "育苗盒数", "个"), ("露台", "支架长", "米")),
    "sport": (("登山队", "折返路程", "公里"), ("跑团", "热身长度", "分钟"), ("皮划艇队", "器材费", "元")),
    "repair": (("维修组", "检测耗时", "小时"), ("工具间", "备件单价", "欧元"), ("收货区", "托盘荷重", "公斤")),
    "perform": (("室内乐团", "联排时长", "小时"), ("布偶剧组", "补演次数", "次"), ("银幕馆", "授权费", "美元")),
}


def corpus(seed=1307):
    rng = random.Random(seed)
    rows = {"train": [], "dev": []}
    for split, templates, worlds, repeats in (
        ("train", TRAIN, TRAIN_WORLDS, 5),
        ("dev", DEV, DEV_WORLDS, 3),
    ):
        for label, forms in templates.items():
            for index, form in enumerate(forms):
                for world, assets in worlds.items():
                    for asset, metric, unit in assets:
                        for value in rng.sample(range(11, 99) if split == "train" else range(101, 200), repeats):
                            quantity = str(value) + unit
                            text = form.format(a=asset, m=metric, q=quantity)
                            offset = text.index(quantity)
                            rows[split].append({
                                "text": text, "quantity": [offset, offset + len(quantity)],
                                "label": label, "family": f"{split}/{label}/{index}",
                                "scenario": f"{split}/{world}", "source": f"constructed-{split}-v1",
                                "template": form,
                            })
    for field in ("family", "scenario", "source", "template"):
        if {row[field] for row in rows["train"]} & {row[field] for row in rows["dev"]}:
            raise ValueError(f"Cross-split overlap on {field}")
    for split in rows:
        texts = [normalize("NFKC", row["text"]).casefold() for row in rows[split]]
        if len(texts) != len(set(texts)):
            raise ValueError(f"Duplicate constructed text in {split}")
    if {row["text"] for row in rows["train"]} & {row["text"] for row in rows["dev"]}:
        raise ValueError("Cross-split text overlap")
    return rows
