"""グラフ・図（matplotlib）の標準の見た目: 日本語も英語も数字も、メイリオの太字。図を作る前に 1 回呼ぶ。

  import sys; sys.path.insert(0, '<skill>/scripts/tools')
  import plot_style; plot_style.apply()

matplotlib は Mac でメイリオを自動では見つけないので、ファイルを直接登録する。確かめ方: python plot_style.py 見本.png"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _env import find_jp_font, find_meiryo


def apply(size=16):
    """標準の文字を matplotlib に設定し、使ったフォントの名前を返す。"""
    import matplotlib as mpl
    from matplotlib import font_manager as fm
    path = find_jp_font()
    if not path:
        print('[plot_style] 日本語の太字フォントが見つかりません。matplotlib の標準の文字を使います')
        return None
    if not find_meiryo() and not os.environ.get('ANIME_FONT'):
        print('[plot_style] メイリオが無いので、代わりの太字を使います:', os.path.basename(path))
    fm.fontManager.addfont(path)
    prop = fm.FontProperties(fname=path)
    name = prop.get_name()
    # 同じ名前の細い方（ヒラギノ W3 など）が選ばれないよう、この太字だけを候補に残す
    fm.fontManager.ttflist = [e for e in fm.fontManager.ttflist if e.name != name or e.fname == path]
    weight = next(e.weight for e in reversed(fm.fontManager.ttflist) if e.fname == path)
    mpl.rcParams.update({
        'font.family': name, 'font.weight': weight, 'axes.labelweight': weight, 'axes.titleweight': weight, 'figure.titleweight': weight,
        'font.size': size, 'axes.unicode_minus': False,
        'mathtext.fontset': 'custom', 'mathtext.rm': name, 'mathtext.it': name, 'mathtext.bf': name,
    })
    return name


if __name__ == '__main__':
    import matplotlib; matplotlib.use('Agg')
    import matplotlib.pyplot as plt, numpy as np
    print(apply())
    x = np.linspace(-3, 3, 300)
    fig, ax = plt.subplots(figsize=(7, 4.5), dpi=120)
    ax.plot(x, np.exp(-x ** 2), 'k', lw=2.5, label='測定 / Data')
    ax.set_xlabel('Delay $\\Delta\\tau$ (ps)'); ax.set_ylabel('Counts (cps)'); ax.set_title('メイリオの太字 Meiryo Bold 0123'); ax.legend()
    fig.tight_layout(); fig.savefig(sys.argv[1] if len(sys.argv) > 1 else 'plot_style.png')
