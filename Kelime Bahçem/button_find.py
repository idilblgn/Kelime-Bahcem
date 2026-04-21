import os

import pygame

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

BACKGROUND_CANDIDATES = [
    os.path.join(SCRIPT_DIR, "arka_plan.png"),
    os.path.join(SCRIPT_DIR, "background_1280x720.png"),
    os.path.join(SCRIPT_DIR, "Assets", "background_1280x720.png"),
    os.path.join(SCRIPT_DIR, "assets", "background_1280x720.png"),
]


def find_background_path():
    for path in BACKGROUND_CANDIDATES:
        if os.path.isfile(path):
            return path
    raise FileNotFoundError(
        "Arka plan bulunamadi. Su dosyalardan birini proje klasorune veya Assets/ icine koyun:\n"
        "  arka_plan.png, background_1280x720.png"
    )


pygame.init()
screen = pygame.display.set_mode((1280, 720))
clock = pygame.time.Clock()

bg = pygame.image.load(find_background_path()).convert()
if bg.get_size() != (1280, 720):
    bg = pygame.transform.scale(bg, (1280, 720))

running = True
while running:
    for event in pygame.event.get():
        if event.type == pygame.QUIT:
            running = False

        if event.type == pygame.MOUSEBUTTONDOWN:
            x, y = pygame.mouse.get_pos()
            print("Koordinat:", x, y)

    screen.blit(bg, (0, 0))
    pygame.display.flip()
    clock.tick(60)

pygame.quit()
