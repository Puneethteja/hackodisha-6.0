import vocabData from '../../../shared/vocabulary.json' with { type: 'json' };

export const VOCAB_VERSION: string = vocabData.version;
export const SEQUENCE_LENGTH: number = vocabData.sequenceLength;
export const POSE_LANDMARK_INDICES: readonly number[] = vocabData.poseLandmarkIndices;
export const NUM_POSE_LANDMARKS: number = POSE_LANDMARK_INDICES.length;
export const NUM_HAND_LANDMARKS: number = vocabData.numHandLandmarks;
export const NUM_TOTAL_LANDMARKS: number = NUM_POSE_LANDMARKS + 2 * NUM_HAND_LANDMARKS;
export const STATIC_DIM: number = NUM_TOTAL_LANDMARKS * 3;
export const FEATURE_DIM: number = vocabData.featureDim;

export const SIGNS: readonly string[] = vocabData.signs;
export const SPECIAL_CLASSES: readonly string[] = vocabData.specialClasses;
export const CLASSES: readonly string[] = vocabData.classes;
export const NUM_CLASSES: number = CLASSES.length;
