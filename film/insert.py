from studio import T


def splash(S, t):
    u = (t - 49.75) / 2
    return S.render(
        t,
        [3 - 6 * u, 222, 48],
        12 - 24 * u,
        43 + 9 * u,
        119 - 25 * u,
        0.0,
        cone=T(y=152.0),
        back=1.4,
        light=-0.66 + u,
        dof=16,
    )
