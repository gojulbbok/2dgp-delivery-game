world = [[], [], []]


def clear():
    for layer in world:
        layer.clear()


def add_object(obj, depth=0):
    world[depth].append(obj)


def update(frame_time):
    for layer in world:
        for obj in layer:
            obj.update(frame_time)


def render(foreground=None, *, after_background=None):
    for depth, layer in enumerate(world):
        for obj in layer:
            if obj is not foreground:
                obj.draw()
        if depth == 0 and after_background is not None:
            after_background()
    if foreground is not None:
        foreground.draw()
