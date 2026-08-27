import random
from datetime import date, timedelta

from django.core.management.base import BaseCommand

from core.models import CustomUser, Student, Subject, Mark


class Command(BaseCommand):
    help = 'Creates demo login accounts and sample student/marks data for testing.'

    def handle(self, *args, **options):
        # --- Users ---
        if not CustomUser.objects.filter(username='admin').exists():
            CustomUser.objects.create_superuser('admin', 'admin@example.com', 'admin12345', role=CustomUser.ROLE_ADMIN)
            self.stdout.write(self.style.SUCCESS('Created admin login -> username: admin / password: admin12345'))

        if not CustomUser.objects.filter(username='teacher1').exists():
            CustomUser.objects.create_user('teacher1', 'teacher1@example.com', 'teacher12345', role=CustomUser.ROLE_TEACHER)
            self.stdout.write(self.style.SUCCESS('Created teacher login -> username: teacher1 / password: teacher12345'))

        if not CustomUser.objects.filter(username='student1').exists():
            user = CustomUser.objects.create_user('student1', 'student1@example.com', 'student12345', role=CustomUser.ROLE_STUDENT)
        else:
            user = CustomUser.objects.get(username='student1')

        # --- Subjects ---
        subject_names = ['Mathematics', 'Physics', 'English', 'Computer Science', 'Chemistry']
        subjects = []
        for name in subject_names:
            subj, _ = Subject.objects.get_or_create(name=name)
            subjects.append(subj)

        # --- Students + Marks ---
        classes = ['Grade 9-A', 'Grade 9-B', 'Grade 10-A']
        existing = Student.objects.count()
        if existing < 5:
            first_names = ['Ali', 'Sara', 'Ahmed', 'Fatima', 'Bilal', 'Ayesha', 'Zain', 'Hina', 'Omar', 'Mariam',
                            'Hamza', 'Noor', 'Usman', 'Sana', 'Faisal', 'Amna', 'Talha', 'Iqra', 'Danish', 'Laiba']
            demo_student = None
            for i in range(1, 21):
                roll = f"R{1000 + i}"
                student, created = Student.objects.get_or_create(
                    roll_no=roll,
                    defaults={
                        'full_name': f"{random.choice(first_names)} {roll}",
                        'class_name': random.choice(classes),
                        'admission_date': date.today() - timedelta(days=random.randint(100, 900)),
                    }
                )
                if i == 1:
                    student.user = user
                    student.save()
                    demo_student = student

                if created or not student.marks.exists():
                    attendance = round(random.uniform(55, 100), 1)
                    for subj in subjects:
                        base = random.uniform(30, 98)
                        marks_obtained = round(max(0, min(100, base + random.uniform(-8, 8))), 1)
                        Mark.objects.create(
                            student=student,
                            subject=subj,
                            exam_name='Mid Term',
                            marks_obtained=marks_obtained,
                            max_marks=100,
                            attendance_percentage=attendance,
                        )
            self.stdout.write(self.style.SUCCESS('Created 20 demo students with sample marks across 5 subjects.'))

        self.stdout.write(self.style.SUCCESS('Demo data ready.'))
        self.stdout.write(self.style.WARNING('Login credentials:'))
        self.stdout.write('  Admin:   admin / admin12345')
        self.stdout.write('  Teacher: teacher1 / teacher12345')
        self.stdout.write('  Student: student1 / student12345')
