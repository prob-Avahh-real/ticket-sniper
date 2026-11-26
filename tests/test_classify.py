"""平台识别测试：URL → 适配器。"""
import pytest

from ticketsniper.core.classify import classify


@pytest.mark.parametrize(
    "url,expected",
    [
        ("https://detail.damai.cn/item.htm?id=1073430956769", "damai"),
        ("https://www.showstart.com/event/194569", "showstart"),
        ("https://www.piaoxingqiu.com/cyx/activity/detail/1", "piaoxingqiu"),
        ("https://piao.meituan.com/shop/123", "maoyan"),
        ("https://www.ticketmaster.com/john-mulaney-tickets/artist/1231400", "ticketmaster"),
        ("https://www.livenation.com/event/xyz", "ticketmaster"),
        ("https://www.axs.com/events/12345", "axs"),
        ("https://dice.fm/event/abcdef-1st-jan-london-tickets", "dice"),
        ("https://www.seetickets.com/event/x/y", "seetickets"),
        ("https://www.eventim.de/event/x", "eventim"),
    ],
)
def test_classify_known(url, expected):
    c = classify(url)
    assert c.platform == expected and c.kind is not None


def test_classify_unknown():
    c = classify("https://random.example.com/event")
    assert not c.ok and "未识别" in c.reason
