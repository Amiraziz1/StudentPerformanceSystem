from django.core.management.base import BaseCommand, CommandError

from core import ml_utils
from core.models import CustomUser, MLModelRun


class Command(BaseCommand):
    help = 'Train and persist the local classification and regression models.'

    def add_arguments(self, parser):
        parser.add_argument('--pass-mark', type=float, default=40)

    def handle(self, *args, **options):
        result = ml_utils.train_models(pass_mark=options['pass_mark'])
        if 'error' in result:
            raise CommandError(result['error'])
        MLModelRun.objects.filter(is_active=True).update(is_active=False)
        user = CustomUser.objects.filter(is_superuser=True).first()
        run = MLModelRun.objects.create(
            trained_by=user,
            classifier_accuracy=result.get('accuracy'),
            regressor_r2_score=result.get('r2_score'),
            training_samples=result['training_samples'],
            classifier_path=result['classifier_path'],
            regressor_path=result['regressor_path'],
            version=MLModelRun.objects.count() + 1,
            features=result.get('features', []),
            target=result.get('target', ''),
            metrics=result,
        )
        self.stdout.write(self.style.SUCCESS(f'Model run {run.version} trained on {run.training_samples} students.'))
        self.stdout.write(f"Classification accuracy: {result.get('accuracy')}")
        self.stdout.write(f"Regression RMSE: {result.get('rmse')}")
