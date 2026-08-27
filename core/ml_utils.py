"""
Machine learning helpers for the Student Performance Analysis & Prediction System.

Trains two models from historical Mark records aggregated per student:
  1. A classifier that predicts Pass/Fail.
  2. A regressor that predicts the expected marks percentage.

Both are trained on two features: average attendance percentage and
average marks percentage from prior records, and are persisted to disk
with joblib so predictions can be made without retraining every time.
"""
from pathlib import Path
from datetime import datetime

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.metrics import accuracy_score, f1_score, mean_absolute_error, mean_squared_error, precision_score, r2_score, recall_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from django.conf import settings

MODEL_DIR = Path(settings.MEDIA_ROOT) / 'models'
MODEL_DIR.mkdir(parents=True, exist_ok=True)


def build_training_dataframe(pass_mark=40):
    """
    Build a per-student training table from Mark records.
    Uses each student's earlier marks to build a simple, explainable feature set:
    average attendance and average marks percentage, with the label being
    whether the student's overall average is a Pass or Fail.
    """
    from .models import Student

    rows = []
    for student in Student.objects.prefetch_related('marks'):
        marks = list(student.marks.order_by('created_at'))
        if len(marks) < 2:
            continue
        history = marks[:-1]
        latest = marks[-1]
        pct_values = [m.percentage() for m in history if m.percentage() is not None]
        att_values = [m.attendance_percentage for m in history if m.attendance_percentage is not None]
        latest_pct = latest.percentage()
        if not pct_values or not att_values or latest_pct is None:
            continue
        avg_pct = float(np.mean(pct_values))
        avg_att = float(np.mean(att_values))
        label = 1 if latest_pct >= pass_mark else 0
        rows.append({
            'student_id': student.id,
            'avg_attendance': avg_att,
            'avg_marks_pct': avg_pct,
            'pass_label': label,
            'target_marks_pct': latest_pct,
        })
    return pd.DataFrame(rows)


def train_models(pass_mark=40, test_size=0.2, random_state=42):
    """
    Train the classifier and regressor. Returns a dict with metrics and
    the file paths the models were saved to, or an 'error' key if there
    was not enough data to train.
    """
    df = build_training_dataframe(pass_mark=pass_mark)

    if len(df) < 8:
        return {
            'error': (
                f"Not enough data to train reliably. Found {len(df)} students with "
                "marks and attendance recorded — please add or upload at least 8 "
                "before training."
            )
        }

    X = df[['avg_attendance', 'avg_marks_pct']]
    y_class = df['pass_label']
    y_reg = df['target_marks_pct']

    class_counts = y_class.value_counts()
    can_stratify = y_class.nunique() > 1 and class_counts.min() >= 2
    stratify = y_class if can_stratify else None
    X_train, X_test, yc_train, yc_test, yr_train, yr_test = train_test_split(
        X, y_class, y_reg, test_size=test_size, random_state=random_state, stratify=stratify
    )

    clf = Pipeline([
        ('scaler', StandardScaler()),
        ('model', RandomForestClassifier(n_estimators=200, random_state=random_state, class_weight='balanced')),
    ])
    clf.fit(X_train, yc_train)
    clf_preds = clf.predict(X_test)
    accuracy = accuracy_score(yc_test, clf_preds) if len(X_test) > 0 else None
    precision = precision_score(yc_test, clf_preds, zero_division=0) if len(X_test) > 0 else None
    recall = recall_score(yc_test, clf_preds, zero_division=0) if len(X_test) > 0 else None
    f1 = f1_score(yc_test, clf_preds, zero_division=0) if len(X_test) > 0 else None

    reg = Pipeline([
        ('scaler', StandardScaler()),
        ('model', RandomForestRegressor(n_estimators=200, random_state=random_state)),
    ])
    reg.fit(X_train, yr_train)
    reg_preds = reg.predict(X_test)
    r2 = r2_score(yr_test, reg_preds) if len(X_test) > 1 else None
    mae = mean_absolute_error(yr_test, reg_preds) if len(X_test) > 0 else None
    rmse = mean_squared_error(yr_test, reg_preds) ** 0.5 if len(X_test) > 0 else None

    version = datetime.now().strftime('%Y%m%d%H%M%S%f')
    clf_path = MODEL_DIR / f'classifier-{version}.joblib'
    reg_path = MODEL_DIR / f'regressor-{version}.joblib'
    joblib.dump(clf, clf_path)
    joblib.dump(reg, reg_path)

    return {
        'accuracy': round(float(accuracy), 4) if accuracy is not None else None,
        'precision': round(float(precision), 4) if precision is not None else None,
        'recall': round(float(recall), 4) if recall is not None else None,
        'f1_score': round(float(f1), 4) if f1 is not None else None,
        'r2_score': round(float(r2), 4) if r2 is not None else None,
        'mae': round(float(mae), 4) if mae is not None else None,
        'rmse': round(float(rmse), 4) if rmse is not None else None,
        'training_samples': len(df),
        'features': ['avg_attendance', 'avg_marks_pct'],
        'target': 'latest_pass_label / latest_marks_pct',
        'version': version,
        'classifier_path': str(clf_path),
        'regressor_path': str(reg_path),
    }


def load_models():
    from .models import MLModelRun

    active = MLModelRun.objects.filter(is_active=True).first()
    if active and active.classifier_path and active.regressor_path:
        clf_path = Path(active.classifier_path)
        reg_path = Path(active.regressor_path)
    else:
        clf_path = MODEL_DIR / 'classifier.joblib'
        reg_path = MODEL_DIR / 'regressor.joblib'
    if not clf_path.exists() or not reg_path.exists():
        return None, None
    try:
        return joblib.load(clf_path), joblib.load(reg_path)
    except (OSError, ValueError, EOFError, ModuleNotFoundError) as exc:
        raise FileNotFoundError(f'Unable to load the trained model: {exc}') from exc


def predict_for_student(attendance_percentage, previous_marks_percentage):
    """
    Returns (predicted_result:str, probability_of_pass:float, predicted_marks:float)
    or raises FileNotFoundError if no trained model is available yet.
    """
    clf, reg = load_models()
    if clf is None or reg is None:
        raise FileNotFoundError("No trained model found. Please train a model first.")

    X = pd.DataFrame([{
        'avg_attendance': attendance_percentage,
        'avg_marks_pct': previous_marks_percentage,
    }])

    pred_label = clf.predict(X)[0]
    proba = clf.predict_proba(X)[0]
    # probability of the "pass" class (label == 1)
    classes = list(clf.classes_)
    pass_index = classes.index(1) if 1 in classes else None
    probability_of_pass = float(proba[pass_index]) if pass_index is not None else float(max(proba))

    predicted_marks = float(reg.predict(X)[0])
    predicted_marks = max(0.0, min(100.0, predicted_marks))

    result = 'Pass' if pred_label == 1 else 'Fail'
    return result, round(probability_of_pass, 4), round(predicted_marks, 2)
