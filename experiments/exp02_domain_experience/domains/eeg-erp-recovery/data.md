# SUNY visual object-recognition EEG

UCI distributes the SMNI object-recognition EEG recordings deposited by Henri Begleiter, Neurodynamics Laboratory, SUNY Health Center at Brooklyn. The TRAIN archive is the historical name of a UCI distribution. There are separate gzip-compressed trials nested in a tar archive. The text header records subject, condition and channel, followed by trial, electrode, sample index and value in microvolts. The recordings use a 256 Hz sampling rate. Verify actual sample counts from the values because the historical header and available samples may differ.

The matching, nonmatching, and single-object conditions belong to a visual task. Multiple observations come from each participant. Keep the participant identifier attached to its trials. See the original data description in this directory for metadata and attribution. UCI lists no usage restrictions in the original data description.
