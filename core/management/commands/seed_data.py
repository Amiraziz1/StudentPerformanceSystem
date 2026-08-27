from .seed_demo_data import Command as SeedDemoDataCommand


class Command(SeedDemoDataCommand):
    help = 'Create development users and fictional academic demo data.'
