from PIL import ImageDraw

from cards import font, panel
from studio import Studio, T


def make():
    S = Studio()
    im = S.render(
        1.71,
        [0, 107, 47],
        16,
        16,
        313,
        0.212,
        display=panel(52),
        flow=0.79,
        fill=0.83,
        light=-0.39,
        ar=-0.19,
        back=1.27,
        cone=T(y=152.0),
        server=T(y=21.75),
        dof=8,
    )
    d = ImageDraw.Draw(im)
    d.text((72, 92), "Float 35", anchor="lt", fill=(252, 252, 250), font=font(142, 580))
    d.text(
        (78, 233),
        "The ultimate pour-over scale.",
        anchor="lt",
        fill=(226, 227, 225),
        font=font(51, 455),
    )
    im.save("Float-35-Cover.png")


if __name__ == "__main__":
    make()
