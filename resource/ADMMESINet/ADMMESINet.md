# ADMM-ESINet: A Deep Unrolling Network for EEG Extended Source Imaging

Ke Liu, Hang Jiang, Hu Yang, Jun Zhang, Zhenghui Gu, Zhuliang Yu, Member, IEEE, Yu Zhang<sup>∗</sup>, Bin Xiao<sup>∗</sup>, Wei Wu<sup>∗</sup>, Senior Member, IEEE

Abstract— Electroencephalography (EEG) source imaging (ESI) methods aim to reconstruct cortical sources from scalp EEG signals, a crucial task for understanding the normal brain as well as brain disorders. Traditional model-driven ESI methods face challenges in real-time reconstruction, while deep neural network (DNN)-based ESI methods often struggle with generalization to new data. To address these issues, we propose ADMM-ESINet, a novel deep unfolding neural network for robust and efficient reconstruction of EEG extended sources. ADMM-ESINet leverages a structured sparsity constraint within a regularization framework and employs the Alternating Direction Method of Multipliers (ADMM) to achieve iterative solutions. By unrolling the ADMM algorithm into a cascaded network architecture, ADMM-ESINet effectively integrates prior knowledge, enabling end-to-end, realtime ESI. Crucially, both the regularization parameters and the spatial transform operator are learned directly from the training data. Numerical results demonstrate that ADMM-ESINet surpasses traditional DNN-based methods in generalization ability and accurately reconstructs the location, extent, and temporal dynamics of extended sources, establishing ADMM-ESINet as a promising method for real-time ESI. The source code for ADMM-ESINet is available at https://github.com/hangj-cache/ADMM-ESINet.

Index Terms— EEG source imaging, ADMM iteration, deep unfolding network, algorithm unrolling.

## I. INTRODUCTION

E <sup>LECTROENCEPHALOGRAPHY</sup> <sup>(EEG)</sup> <sup>Source</sup> <sup>Imaging</sup> <sup>(ESI)</sup>involves the reconstruction of cortical activities from scalp EEG involves the reconstruction of cortical activities from scalp EEG signals, a well-known EEG inverse problem. ESI methods enable detailed spatiotemporal analysis of various brain functions and are essential for diagnosing neurological disorders. However, the number of scalp electrodes is much lower than the potential cortical sources.

As a result, ESI is a highly ill-posed inverse problem, meaning there are infinitely many cortical source configurations that can generate the observed EEG signals [1]–[3].

To achieve a unique inverse solution, it is essential to apply prior constraints to limit the solution space. The minimum norm estimate (MNE) [4] is a traditional spatial constraint technique. It utilizes L<sub>2</sub>- norm regularization to estimate the brain sources. The goal is to find a solution that fits the EEG recordings while minimizing energy. However, MNE solutions tend to prioritize superficial sources. To address the depth bias inherent in the MNE method, the weighted MNE (wMNE) [5] assigns different weights to each source. Low-resolution electromagnetic tomography (LORETA) [6], [7] is another approach that assumes spatial smoothness and uses the Laplacian matrix to create spatial constraints. The core concept is to minimize the secondorder spatial derivatives of the source distribution to maintain spatial coherence and smoothness among neighboring sources. Although L<sub>2</sub>- norm based ESI methods have low computational complexity, they suffer from overly diffused cortical reconstructions [8], [9].

To improve spatial resolution, source imaging techniques with sparsity constraints have been suggested, such as Sparse Source Imaging (SSI) [10] and Sparse Bayesian Learning (SBL) [11]–[13] within the Bayesian context. However, ESI algorithms with sparsity constraints often only identify a limited number of active sources, giving little insight into the source’s coverage [14]. Several studies have put forward ESI approaches that aim to estimate both the location and size of cortical source activity based on sparsity in spatial transform domains. For instance, Structured Sparse Source Imaging (SISSY) [15] leverages the L<sub>21</sub>-norm on both the source and variation domains, leading to accurate estimations of source extents and locations. Subsequently, Sohrabpour et al. [16] introduced IRES, which enforces sparsity on the solution and its gradient, ensuring a focused source extension. Notably, IRES employs an iterative reweighting schedule that automatically sets background activity to zero and rapidly converges to focused extended sources without the need for any posthoc thresholding algorithms, subjective or datadriven. In the Bayesian probabilistic realm, Liu et al. [17] utilized the automatic relevance determination (ARD) prior to penalize the source gradient and estimated the sources through an iterative reweighting approach, eliminating the need for subjective or posthoc thresholds to determine source extent.

All the previously mentioned methods are model-driven ESI approaches that use physiological or mathematical assumptions to limit the solution space of the ESI problem, resulting in source reconstructions that are both generalizable and interpretable. However, their performance is highly dependent on the prior constraints. Additionally, manual selection of algorithm hyperparameters is required, making it difficult to achieve optimal source reconstruction results [18]. Moreover, the repetitive and cumbersome numerical computations needed for new EEG data hinder the real-time reconstruction of corresponding cortical neural activities.

With the rise of deep learning, deep neural networks (DNNs) have shown the ability to automatically learn the relationship between inputs and outputs from large datasets, using stacked nonlinear layers [18]–[20]. This approach avoids the challenges of explicitly defining regularization terms, instead implying these constraints through the weights and connections in the trained neural network. Once the network is well-trained and model parameters are $\operatorname { s e t } ,$ it can quickly reconstruct the cortical neural activity for new EEG signals, offering excellent real-time performance. By training the network on a diverse dataset that covers various features like different noise levels and source configurations, the model is expected to perform well under various conditions [18], [20]. However, in contrast to model-driven ESI methods, current deep learning-based ESI approaches struggle with generalization. If the spatiotemporal characteristics of synthetic EEG data significantly differ from real brain activity neurodynamics, the performance of DNNs in ESI is compromised.

To merge the generalization ability of model-driven ESI algorithms with the real-time efficiency of data-driven deep learning ESI algorithms, we introduce a deep unfolding neural network, ADMM-ESINet. This network leverages structured sparse constraints and algorithm unrolling techniques to reconstruct EEG extended sources. Initially, we frame the ESI problem within a regularization framework using $L _ { 2 1 }$ -norm constraints in both the source and variation domains. The ADMM [21] algorithm is employed to solve the optimization function, producing iterative formulas that are then unrolled into a series of network layers via algorithm unrolling techniques [22], [23]. This approach naturally retains the interpretability of the iterative process [24]. Utilizing the deep unfolding network, ADMM-ESINet learns the mapping between EEG signals and brain source signals from extensive training data. After training, the network can estimate source signals for new EEG data within milliseconds. The main contributions of this paper are as follows.

1) The ADMM-ESINet is a deep unrolling network for EEG source imaging, reformulating the ADMM algorithm as a deep network. This design enables the integration of prior knowledge from the ESI model, enhancing generalization and interpretability compared to conventional deep learning-based ESI methods.

2) ADMM-ESINet significantly improves real-time performance over traditional model-driven ESI methods and features fewer parameters and better generalization than conventional deep learning methods.

The rest of this paper is organized as follows. Section II introduces the proposed ADMM-ESINet method. Section III presents the simulation design and the performance evaluation metrics. In Section IV, we introduce the experimental results on simulated and real EEG data, followed by the discussion in Section V and a brief conclusion in Section VI.

## II. METHOD

## A. Background

Mathematically, the relationship between EEG and cortical source signals can be expressed as the following linear function [25]

$$
\boldsymbol {X} = \boldsymbol {L} \boldsymbol {S} + \varepsilon\tag{1}
$$

where $\begin{array} { r l r } { { \pmb X } } & { = } & { \left[ { \pmb x } _ { 1 } , \ldots , { \pmb x } _ { t } , \ldots , { \pmb x } _ { N _ { t } } \right] \quad \in \quad \mathbb { R } ^ { N _ { c } \times N _ { t } } } \end{array}$ represents the EEG signal of $N _ { c }$ electrodes at $N _ { t }$ time points. ${ \textbf { \textit { s } } } =$ $\left[ \pmb { s } _ { 1 } , \ldots , \pmb { s } _ { t } , \ldots , \pmb { s } _ { N _ { t } } \right] \ \in \ \mathbb { R } ^ { N _ { s } \times N _ { t } }$ represents the dynamic process of $N _ { s }$ sources at $N _ { t }$ time points. $\pmb { L } = \left[ \pmb { L } _ { i j } \right] _ { N _ { c } \times N _ { s } }$ is the lead field matrix that indicates the sensitivity of $N _ { c }$ EEG electrodes to $N _ { s }$ sources. To obtain L, numerical methods such as finite element model (FEM) [26] or boundary element model (BEM) [27] can be utilized. ε is the measurement noise.

The purpose of ESI is to estimate the corresponding source signal S from given EEG signal X. However, since $N _ { s }$ is much larger than $\mathit { N } _ { c } ,$ the ESI problem is a highly under-determined inverse problem, with infinite solutions that can satisfy Eq. (12). In traditional model-driven ESI methods, it is essential to apply specific prior constraints (mathematical, anatomical, physiological, or functional) to limit the solution space. In this work, we used temporal basis functions (TBFs) to represent the temporal information of cortical activities, assuming the source matrix S is a linear combination of K TBFs, $\begin{array} { r } { \pmb { \Phi } = \left[ \mp \phi _ { 1 } , \cdot \cdot \cdot , \phi _ { k } \right] ^ { \top } \in \mathbb { R } ^ { K \times T } } \end{array}$ , where $\phi _ { k } ~ \in ~ \mathbb { R } ^ { T \times 1 }$ denotes the kth TBF. TBFs were obtained by applying singular value decomposition (SVD) to the EEG signal X [28]. We projected both the EEG signal X and the source signal S into the subspace spanned by these K TBFs, resulting in $\tilde { \pmb { X } } = \pmb { X } \pmb { \Phi } ^ { \top } \in \mathbb { R } ^ { N _ { c } \times K }$ , and $\pmb { \hat { \tilde { S } } } = S \pmb { \Phi } ^ { \dagger } \in \mathbb { R } ^ { N _ { s } \times K }$ . The mathematical model (1) can then be rewritten as [17]:

$$
\tilde {\boldsymbol {X}} = \boldsymbol {L} \tilde {\boldsymbol {S}} + \tilde {\varepsilon}\tag{2}
$$

where $\tilde { \pmb { \varepsilon } } = \pmb { \varepsilon } \pmb { \Phi } ^ { \top } \in \mathbb { R } ^ { N _ { c } \times K }$ . The final brain source $S$ was obtained by inversely mapping the TBFs, $\mathrm { i } . \mathrm { e } . , S = \tilde { S } \Phi$ . For simplicity, the remainder of the paper will use X and S to replace $\tilde { X }$ and ${ \tilde { S } } .$ The estimated source $\hat { S }$ is given by

$$
\hat {\boldsymbol {S}} = \arg \min _ {\boldsymbol {S}} f (\boldsymbol {X} - \boldsymbol {L} \boldsymbol {S}) + h (\boldsymbol {S})\tag{3}
$$

where $f \left( \cdot \right)$ is the residual fitting term. $h \left( S \right)$ is the regularization term, representing a prior constraint. Typically, model-driven ESI methods iteratively optimize the cost function in Eq. (3) to obtain cortical sources, requiring numerous iterations for each EEG trial and hindering real-time ESI calculations. Moreover, setting the hyperparameters in the cost function is not a trivial task.

On the other hand, the deep-learning based ESI methods only require a large amount of EEG data to achieve an end-to-end mapping from EEG signals to source signals.

$$
\pmb {X} \stackrel {P _ {\theta} (\cdot)} {\rightarrow} \pmb {S}\tag{4}
$$

where $P _ { \theta } \left( \cdot \right)$ denotes a projection learned through deep neural networks (DNNs). DNNs for ESI are trained on a large dataset of synthetic EEG and corresponding brain source data. The weights and nonlinear connections within the trained neural network represent the relationship between scalp EEG and cortical signals. Once the DNN parameters are established during training, we can reconstruct cortical neural electrical activity from EEG signals in milliseconds, achieving real-time performance. However, if the spatiotemporal characteristics of the synthetic data differ significantly from those of real EEG datasets, the DNNs for ESI exhibit poor generalization. Additionally, the black-box nature of existing DNNs for ESI makes the source estimation results difficult to interpret, lacking the interpretability of traditional ESI methods.

To combine the generalization and interpretability of model-driven ESI methods with the real-time efficiency of DNNs, we propose an innovative deep neural network structure called ADMM-ESINet, which employs algorithm unrolling to tackle the ESI inverse problem.

## B. Architecture ofthe Proposed Neural Network

The proposed neural network, ADMM-ESINet, is built by unfolding the iterative process of model-driven ESI methods with a structured sparse constraint. We assume that the EEG measurement noise follows a Gaussian distribution and use structured sparsity [15] to represent the spatial distribution of cortical sources, defined as $h ( \boldsymbol { S } ) \bar { \mathbf { \xi } } = \lambda _ { 1 } \| \boldsymbol { V } \boldsymbol { S } \| _ { 2 1 } + \lambda _ { 2 } \| \boldsymbol { S } \| _ { 2 1 }$ , where the $L _ { 2 1 }$ norm of matrix $\pmb { Y } \in \mathbb { R } ^ { P \times Q }$ is defined as $\begin{array} { r } { \| \pmb { Y } \| _ { 2 , 1 } = \sum _ { i = 1 } ^ { P } \sqrt { \sum _ { j = 1 } ^ { Q } y _ { i j } ^ { 2 } } . \ V } \end{array}$ is a spatial transform operator, which can be manually determined (e.g., the variation operator and the Laplacian operator) [29] or learned from the EEG data.

![](images/b909d886dcc8e741e9e58e0cb80b60ef2fe68536ae0cf3e6c0c496b1668c3f1c.jpg)  
Fig. 1. Overall architecture of ADMM-ESINet. Each block consists of three network layers corresponding to the reconstruction layer $S ^ { ( n ) }$ , the multiplication update layer $M ^ { ( n ) }$ , and the auxiliary variable update layer $Z ^ { ( n ) }$ . Specifically, Z is decomposed into multiple iterations of convolution layers $( C _ { 1 } , C _ { 2 } )$ , nonlinear activation layers (H), addition layers (A), and subtraction layers (Sub).

Hence, the source S is obtained as

$$
\hat {\boldsymbol {S}} = \underset {\boldsymbol {S}} {\operatorname{argmin}} \frac {1}{2} \| \boldsymbol {X} - \boldsymbol {L} \boldsymbol {S} \| _ {\mathcal {F}} ^ {2} + \lambda_ {1} \| \boldsymbol {V} \boldsymbol {S} \| _ {2 1} + \lambda_ {2} \| \boldsymbol {S} \| _ {2 1}\tag{5}
$$

Eq. (5) can be efficiently solved using the ADMM algorithm. By introducing the auxiliary variable Z, we have

$$
\begin{array}{l} \hat {\boldsymbol {S}} = \underset {\boldsymbol {S}} {\operatorname{argmin}} \frac {1}{2} \| \boldsymbol {X} - \boldsymbol {L} \boldsymbol {S} \| _ {\mathcal {F}} ^ {2} + \lambda_ {1} \| \boldsymbol {V} \boldsymbol {Z} \| _ {2 1} + \lambda_ {2} \| \boldsymbol {Z} \| _ {2 1} \\ \text {s.t.,} \boldsymbol {Z} = \boldsymbol {S} \end{array}\tag{6}
$$

The augmented Lagrangian function can be derived as

$$
\begin{array}{l} \mathcal {L} (\boldsymbol {S}, \boldsymbol {Z}, \boldsymbol {N}) = \frac {1}{2} \| \boldsymbol {X} - \boldsymbol {L S} \| _ {\mathcal {F}} ^ {2} + \lambda_ {1} \| \boldsymbol {V Z} \| _ {2 1} + \lambda_ {2} \| \boldsymbol {Z} \| _ {2 1} \\ \qquad + \operatorname{trace} (\boldsymbol {N} ^ {\top} (\boldsymbol {Z} - \boldsymbol {S})) + \frac {\rho}{2} \| \boldsymbol {Z} - \boldsymbol {S} \| _ {\mathcal {F}} ^ {2} \end{array}\tag{7}
$$

Let $\begin{array} { r } { M = { \frac { 2 N } { \rho } } } \end{array}$ , Eq. (7) is rewritten as

$$
\begin{array}{c} \mathcal {L} (\boldsymbol {S}, \boldsymbol {Z}, \boldsymbol {M}) = \frac {1}{2} \| \boldsymbol {X} - \boldsymbol {L} \boldsymbol {S} \| _ {\mathcal {F}} ^ {2} + \lambda_ {1} \| \boldsymbol {V} \boldsymbol {Z} \| _ {2 1} + \lambda_ {2} \| \boldsymbol {Z} \| _ {2 1} \\ + \frac {\rho}{2} \| \boldsymbol {Z} - \boldsymbol {S} + \boldsymbol {M} \| _ {\mathcal {F}} ^ {2} - \frac {\rho}{2} \| \boldsymbol {M} \| _ {\mathcal {F}} ^ {2} \end{array}\tag{8}
$$

where M denotes the Lagrange multiplier, $\rho > 0$ is the penalty parameter. Afterwards, the alternated updating of S, Z, and M is achieved by minimizing Eq. (8),

$$
\left\{ \begin{array}{l} \boldsymbol {S} ^ {(n)} = \underset {\boldsymbol {S}} {\operatorname{argmin}} \frac {1}{2} \| \boldsymbol {X} - \boldsymbol {L} \boldsymbol {S} \| _ {\mathcal {F}} ^ {2} + \frac {\rho}{2} \| \boldsymbol {Z} - \boldsymbol {S} + \boldsymbol {M} \| _ {\mathcal {F}} ^ {2} \\ \boldsymbol {Z} ^ {(n)} = \underset {\boldsymbol {Z}} {\operatorname{argmin}} \lambda_ {1} \| \boldsymbol {V} \boldsymbol {Z} \| _ {2 1} + \lambda_ {2} \| \boldsymbol {Z} \| _ {2 1} + \frac {\rho}{2} \| \boldsymbol {Z} - \boldsymbol {S} + \boldsymbol {M} \| _ {\mathcal {F}} ^ {2} \\ \boldsymbol {M} ^ {(n)} = \boldsymbol {M} ^ {(n - 1)} + \eta (\boldsymbol {S} ^ {(n)} - \boldsymbol {Z} ^ {(n)}) \end{array} \right.\tag{9}
$$

where η is the dual ascent update rate.

Based on the algorithm derivation described above, each iterative step in Eq. (9) can be expanded using the algorithm unrolling technique, resulting in a layer for each component: the reconstruction layer $\dot { S } ^ { ( n ) }$ , the multiplication update layer ${ \cal M } ^ { ( n ) }$ , and the auxiliary variable update layer ${ \boldsymbol { Z } } ^ { ( n ) }$ . These layers are then combined as a block of the network, and the entire network structure is built from multiple such blocks. The overall network structure is illustrated in Fig. 1. L and X serve as inputs of the network, ultimately computing the reconstructed source signals S.

1) Reconstruction Layer ${ \mathsf S } ^ { ( \mathsf n ) }$ : Based on Eq. (9), the source S is updated as

$$
\boldsymbol {S} ^ {(n)} = \left(\boldsymbol {L} ^ {\top} \boldsymbol {L} + \rho \boldsymbol {I}\right) ^ {- 1} \left[ \boldsymbol {L} ^ {\top} \boldsymbol {X} + \rho \left(\boldsymbol {Z} ^ {(n - 1)} - \boldsymbol {M} ^ {(n - 1)}\right) \right],\tag{10}
$$

The reconstruction layer takes $z ^ { ( n - 1 ) }$ and $M ^ { ( n - 1 ) }$ from the $( n -$ 1)th block as inputs, producing the following output:

$$
\boldsymbol {S} ^ {(n)} = \left(\boldsymbol {L} ^ {\top} \boldsymbol {L} + \rho^ {(n)} \boldsymbol {I}\right) ^ {- 1} \left[ \boldsymbol {L} ^ {\top} \boldsymbol {X} + \rho^ {(n)} \left(\boldsymbol {Z} ^ {(n - 1)} - \boldsymbol {M} ^ {(n - 1)}\right) \right] _ {(1)}\tag{11}
$$

where $\rho ^ { ( n ) }$ is the learnable penalty parameter in the nth block. The output $S ^ { ( n ) }$ of this layer serves as the input for ${ \cal M } ^ { ( n ) }$ and ${ \boldsymbol { Z } } ^ { ( n ) }$ Specifically, when $n \stackrel { . } { = } 1 , Z ^ { ( 0 ) }$ and ${ \cal M } ^ { ( 0 ) }$ do not exist, the output of the reconstruction layer in the first block is taken as

$$
\boldsymbol {S} ^ {(1)} = \left(\boldsymbol {L} ^ {\top} \boldsymbol {L} + \rho^ {(1)} \boldsymbol {I}\right) ^ {- 1} \boldsymbol {L} ^ {\top} \boldsymbol {X}\tag{12}
$$

2) Multiplication update layer ${ \mathsf { M } } ^ { ( { \mathsf { n } } ) }$ : This layer is constructed based on the multiplication update process ${ \cal M } ^ { ( n ) }$ in Eq. (9). It takes $M ^ { ( n - 1 ) }$ from the $( n - 1 ) t h$ block and $S ^ { ( n ) } , ( Z ^ { ( n ) } )$ from the nth block as inputs. The output is

$$
\boldsymbol {M} ^ {(n)} = \eta_ {1} ^ {(n)} \boldsymbol {M} ^ {(n - 1)} + \eta_ {2} ^ {(n)} \boldsymbol {S} ^ {(n)} - \eta_ {3} ^ {(n)} \boldsymbol {Z} ^ {(n)}\tag{13}
$$

where η<sub>1</sub>, η<sub>2</sub>, η<sub>3</sub> represent the learnable parameters in the nth block. 3) Auxiliary variable update layer ${ \cal Z } ^ { ( \mathfrak { n } ) }$ : Inspried by prior study [24], [30], $\vec { z ^ { ( n ) } }$ in Eq. (9) can be approximated using the gradient (or sub-gradient) descent algorithm as

$$
\begin{array}{c} \boldsymbol {Z} ^ {(n, k)} = \boldsymbol {Z} ^ {(n, k - 1)} - r \left[ \rho \boldsymbol {Z} ^ {(n, k - 1)} - \rho \left(\boldsymbol {S} ^ {(n)} + \boldsymbol {M} ^ {(n - 1)}\right) \right. \\ \quad \left. + \lambda_ {1} \boldsymbol {V} ^ {\top} \mathcal {H} \left(\boldsymbol {V} \boldsymbol {Z} ^ {(n, k - 1)}\right) + \lambda_ {2} \mathcal {H} \left(\boldsymbol {Z} ^ {(n, k - 1)}\right) \right] \\ = \mu_ {1} \boldsymbol {Z} ^ {(n, k - 1)} + \mu_ {2} \left(\boldsymbol {S} ^ {(n)} + \boldsymbol {M} ^ {(n - 1)}\right) \\ \quad - \tilde {\lambda} _ {1} \boldsymbol {V} ^ {\top} \mathcal {H} \left(\boldsymbol {V} \boldsymbol {Z} ^ {(n, k - 1)}\right) - \tilde {\lambda} _ {2} \mathcal {H} \left(\boldsymbol {Z} ^ {(n, k - 1)}\right) \end{array}\tag{14}
$$

where r denotes the step size in the gradient descent algorithm, $\mu _ { 1 } = 1 - r \rho , \mu _ { 2 } = r \rho , \tilde { \lambda } _ { 1 } = r \lambda _ { 1 } , \tilde { \lambda } _ { 2 } = r \lambda _ { 2 } . \mathcal { H } ( \cdot )$ represents a nonlinear transformation with respect to the $L _ { 2 1 }$ norm. $k \in$ $\{ 1 , 2 , \ldots , N _ { t } \}$ represents the number of iterations of the gradient descent. Hence, $\dot { { \boldsymbol Z } } ^ { ( \dot { n } ) } = { \boldsymbol Z } ^ { ( n , N _ { t } ) }$ . According to its iteration in Eq. (14), decompose and generalize the operations $\mathsf { \bar { V } } ^ { \top } \mathcal { H } \left( V Z ^ { ( n , k - 1 ) } \right)$ and $\mathcal { H } \left( Z ^ { ( n , k - 1 ) } \right)$ are two convolutional layers and a nonlinear activation layer. Then, addition layer and subtraction layer are defined to calculate $Z ^ { ( n , k ) }$ . Fig. 2 illustrates the data iteration update process of this layer.

For the computation of V and $V ^ { \top }$ in $\operatorname { E q . }$ . (14), we defined two convolutional layers $C _ { 1 }$ and $C _ { 2 }$ , which operate the inputs $z ^ { ( n , k - 1 ) }$ and $h ^ { ( n , k ) }$ as

$$
\begin{array}{r} c _ {1} ^ {(n, k)} = w _ {1} ^ {(n, k)} * z ^ {(n, k - 1)} + b _ {1} ^ {(n, k)} \\ c _ {2} ^ {(n, k)} = w _ {2} ^ {(n, k)} * h ^ {(n, k)} + b _ {2} ^ {(n, k)} \end{array}\tag{15}
$$

where ∗ denotes a linear convolution operation. $w _ { 1 } ^ { ( n , k ) }$ and $w _ { ? } ^ { ( n , k ) }$ represent filters used to perform linear convolution operations. To extract spatial information between brain sources, we set up two convolutional modules, denoted as $c _ { 1 } ^ { ( n , k ) }$ and $c _ { 2 } ^ { ( n , k ) } , b _ { 1 } ^ { ( n , k ) }$ and $b _ { 2 } ^ { ( n , k ) }$ are bias vectors.

The activation layer (H) performs a nonlinear transformation corresponding to $\mathcal { H } ( \cdot )$ in Eq. (14).

$$
\mathcal {H} (\mathbf {Y}) = y _ {m, n} \left(1 - \frac {\lambda}{\| \mathbf {y} _ {m} \| _ {2}}\right) ^ {+}\tag{16}
$$

where ${ \mathbf { \nabla } } _ { \pmb { y } _ { m } }$ is the mth column of $\mathbf { Y } , \mathbf { \xi } \lambda$ is a hyperparameter. The function $( \cdot ) ^ { + }$ is defined as $( a ) ^ { + } = \operatorname* { m a x } ( a , 0 )$ [31].

The addition layer (A) and subtraction layer (Sub) perform a simple weighted summation and subtraction operation. The output of $\mathbf { \Sigma } _ { \mathbf { A } } ^ { \mathbf { \Sigma } } ( { } ^ { n } ) \mathbf { \Sigma } _ { \mathrm { i s } } ^ { \mathbf { \Sigma } } Z ^ { ( n , 0 ) } = \mathbf { S } ^ { ( n ) } + \mathbf { M } ^ { ( n - 1 ) }$ . Starting from the initial value ${ \boldsymbol z } ^ { ( n , 0 ) }$ , through multiple convolutions, iterations, and nonlinear operations, we can obtain $\dot { \mathbf { \xi } } _ { Z } ^ { ( n , k - 1 ) } , \mathbf { \alpha } _ { c 2 } ^ { ( n , k ) }$ and $\boldsymbol { h } ^ { ( n , k ) }$ from the previous layer, the final output of Sub is

$$
\mathbf {Z} ^ {(n, k)} = \mu_ {1} ^ {(n, k)} \mathbf {Z} ^ {(n, k - 1)} + \mu_ {2} ^ {(n, k)} \mathbf {Z} ^ {(n, 0)} - c _ {2} ^ {(n, k)} - \tilde {h} ^ {(n, k)}\tag{17}
$$

where $\mu _ { 1 } ^ { ( n , k ) } , \ \mu _ { 2 } ^ { ( n , k ) }$ are learnable weighted parameters, $\tilde { h } ^ { ( n , k ) }$ represents the result of directly applying the nonlinear transformation operation $\mathcal { H } ( \cdot )$ to $Z ^ { ( n , k - 1 ) }$ . Hence, the final output of Sub is the update value of $z .$

The loss function of ADMM-ESINet is the mean squared error (MSE) between the simulated source $S _ { g }$ and the reconstructed source $S _ { r e }$ , which is defined as

$$
L _ {S} \left(\pmb {S} _ {g}, \pmb {S} _ {r e}\right) = \frac {1}{N} \sum_ {i} ^ {N} \left\| \pmb {S} _ {g} ^ {(i)} - \pmb {S} _ {r e} ^ {(i)} \right\| _ {\mathcal {F}} ^ {2}\tag{18}
$$

## C. Training Details

In this study, we utilized MATLAB to generate synthetic source and corresponding EEG data, while the training of ADMM-ESINet was performed using the PyTorch framework. We employed the Adam optimizer to update network parameters and minimize the loss function, with a learning rate set to $\mathrm { { \dot { 1 } 0 ^ { - 3 } } }$ . We initialized $\rho = 5 0 0 0 0$ $\mu _ { 1 } ~ = ~ 1 , ~ \mu _ { 2 } ~ = ~ 1 , ~ \lambda _ { 1 } ~ = ~ 0 . 0 1 , ~ \lambda _ { 2 } ~ = ~ 0 . 0 1 , ~ \eta _ { 1 } ~ = ~ 1 , ~ \eta _ { 2 } ~ = ~ 1$ and $\eta _ { 3 } = 1$ . The maximum number of training epochs was limited to 200. To prevent overfitting and speed up the training process, we implemented an early stopping strategy, halting training when the relative change between consecutive loss values fell below a threshold of $1 0 ^ { - \bar { 4 } }$ . The source code of ADMM-ESINet is available at https://github.com/hangj-cache/ADMM-ESINet.

## III. SIMULATION DESIGN AND PERFORMANCE METRICS

To validate the performance of ADMM-ESINet, we employed four model-driven ESI methods (i.e., wMNE [5], LOTETA [6], [7], SBL [11]–[13] and SISSY [15], and one deep-learning based ESI method (i.e., DST-CedNet [19]) as benchmark models.

## A. Numerical Simulation

Due to the lack of ground truth, we conducted extensive Monte Carlo numerical simulations. We obtained the cerebral cortical surface by partitioning the white/gray matter boundary from default MR images of MNI/ICBM152 using the Brainstorm toolbox [32]. The cortex surface was then reduced to 1024 vertices to create the source space. A sensor template was set up for a 64-channel Neuroscan Quikcap system. The lead field matrix was computed using boundary element method (BEM) via the OpenMEEG [33] plugin in Brainstorm. After establishing the head model, we simulated the extended source, generating a substantial amount of synthetic data samples.

The source and EEG signals are simulated through these steps: (1) Randomly select one or more seeds from 1024 sources. (2) Incrementally add adjacent triangular grids to create an extended source of a specified area. (3) Simulate the time courses of these extended sources as Gaussian sinusoidal waves, sin $. ( 2 \pi f t ) \exp ^ { - ( ( t - \tau ) / \omega ) ^ { 2 } }$ (4) To simulate background activity, we introduced noise interference $S _ { n o i s e }$ . We randomly selected five clusters, not in the actual source regions, as noise sources with areas between 3 and $5 ~ \mathrm { c m ^ { 2 } }$ . These sources were influenced by pink noise with $\textbf { a } 1 / f$ spectral density. The final simulated source signal S was created by combining the normalized $S _ { r e a l }$ and $S _ { n o i s e }$ at a specific signalto-noise/interference ratio (SNIR). Clean EEG signals were then obtained by multiplying these combined signals by the lead-field matrix L.

$$
\pmb {S} = \frac {\pmb {S} _ {r e a l}}{\| \pmb {S} _ {r e a l} \| _ {\mathcal {F}}} + \varphi \frac {\pmb {S} _ {n o i s e}}{\| \pmb {S} _ {n o i s e} \| _ {\mathcal {F}}}\tag{19}
$$

(5) Finally, add Gaussian white noise to the clean EEG data at a specified signal-to-noise ratio (SNR), defined as $1 0 \mathrm { l o g } _ { 1 0 } \frac { \| \pmb { L S } \| _ { \mathcal { F } } ^ { 2 } } { \| \pmb { \varepsilon } \| _ { \mathcal { F } } ^ { 2 } }$

During Monte Carlo numerical simulations, the performance of ADMM-ESINet was evaluated across three scenarios.

1) Single source with different SNRs: the source area is $8 ~ \mathrm { { c m } ^ { 2 } }$ and SNRs are -5 dB, 0 dB, 5 dB, and 10 dB.

2) Single source with different sizes: the sizes of the source are $5 \ \mathrm { c m } ^ { 2 } , 1 0 \ \mathrm { c m } ^ { 2 } , 1 8 \ \mathrm { c m } ^ { 2 }$ , and $3 2 ~ \mathrm { c m ^ { 2 } }$ , with the signal-to-noise ratio set at 5 dB.

3) Two sources with different spatial patterns: The spatial location of the source is set to the same side and the opposite side of the brain, with two scenarios of source extent set at $8 ~ \mathrm { { c m } ^ { 2 } }$ and 18 cm<sup>2</sup>, respectively. The SNR is uniformly set to 5 dB.

In the aforementioned scenarios, unless otherwise specified, the SNR and the SNIR are both set to 5 dB, with the brain source size set to $8 ~ \mathrm { { c m } ^ { 2 } }$

For the deep-learning-based ESI methods, we created a training dataset by randomly varying the SNR (-5 dB, 0 dB, 5 dB, 10 dB) and source extent (5, 10, 18, and 32 cm²), resulting in a total of 40,000 samples. After training the DNNs, we tested their performance across all conditions using a separately generated test set, with each scenario uniformly having 100 validation samples.

## B. Performance Metrics

We used four quantitative metrics to evaluate the performance of all ESI methods in source reconstruction.

1) The area under the receiver operating characteristic (ROC) curve (AUC) [34], which is used to assess the sensitivity of algorithms.

2) Spatial dispersion (SD) [17], which measures the spatial blurring of the estimated source compared to the ground truth.

3) The distance of localization error (DLE) [35], which measures the accuracy of the estimated source localization.

![](images/45fe472a08b150b7c9c1a6ac1a8ac8d28589605ea7cfd478af1da3e58486fd2c.jpg)  
Fig. 2. Iteration update process of $Z ^ { ( n ) }$ . The solid arrow indicates the data flow in the forward pass.

![](images/32018a3eb4e3443763d423628c876727a75a23caef36ab37d92e00807c96e7ab.jpg)  
Ground-Truth

![](images/cb299d6c0c235707832792f5bfd27c65ceb868c3725b374062b88e368b31f850.jpg)  
block1

![](images/f653921dfbfe64c50ddf92d1803f5c046816fa5ec4ffba921145cf3dc96a509c.jpg)  
block2

![](images/85707259b537dca4bb4915e7b285bb6ca2c777a16d764b5c2caa572f4df1eee0.jpg)  
block3

![](images/0fc636c1d4cbd152814c2ae615e3d2a7e83385346fac03b9ed2efbde2dcd578b.jpg)  
block4

![](images/9f4f23a85225c82279451a619db8badbe3f99fa3e8f62e32b7aa47cb4cbbcfd4.jpg)  
block5

![](images/df9f6891933df3d8c9275bc8d38659069f26e6c2a63df25a211d528d4beba16f.jpg)  
block6

![](images/331197a8b24e93e6ba5d65565b35b848d15e9b469a4ff02cbc4e37c57d1cf337.jpg)  
block7

Fig. 3. Imaging results of each block in ADMM-ESINet. A source with $8 \ : { \mathsf { c m } } ^ { 2 }$ is simulated. In the 6th block, the results converge and remain unchanged in subsequent blocks.

4) The relative mean square error (RMSE) [36], which evaluates the ability of each method to reconstruct the source time course.

For ESI methods, a higher AUC and lower DLE, SD, and RMSE are preferred. Detailed calculations for these metrics are provided in [37]. We used the Kruskal-Wallis test [38] to assess significance. If the test results were significant, we performed Wilcoxon rank sum tests adjusted by the false discovery rate (FDR) to determine if ADMM-ESINet significantly outperforms each benchmark algorithm. The imaging threshold for source imaging was set using Otsu’s method [39].

## IV. RESULTS

## A. Results of simulated data analysis

1) Effect of the Number of Blocks: ADMM-ESINet is constructed by stacking several identical blocks derived from ADMM iterations. Figure 3 illustrates the imaging results of each block. The accuracy of estimations improves with the number of blocks. For ADMM-ESINet with six unrolling blocks, the estimated source aligns well with the ground truth, and this consistency holds for networks with more than six blocks. We utilized six unrolling blocks in ADMM-ESINet for the subsequent experiments.

2) Influence of SNRs: Fig. 4 illustrates the performance metrics of each algorithm at different SNRs. All algorithms show an increase in AUC and a decrease in SD, DLE, and RMSE with higher SNR. ADMM-ESINet consistently outperforms all others except SBL at every SNR, achieving the highest AUC $( p < 0 . 0 5 )$ and the lowest SD $( p < 0 . 0 5 )$ , DLE $( p < 0 . 0 5 )$ , and RMSE $( p < 0 . 0 5 )$ . Notably, at low SNR levels $( \mathbf { e . g . , - 5 \ d B } )$ , ADMM-ESINet significantly outshines its counterparts. As SNR rises, AUC for wMNE and LORETA steadily improves while DLE and SD decrease, demonstrating their noise sensitivity. In contrast, ADMM-ESINet maintains stable performance metrics across varying SNRs.

Fig. 5 presents an imaging example under varying SNRs. Both wMNE and LORETA yield overly diffuse source estimates, as they spread source activity across the entire cortical surface instead of focusing on specific regions. The smoothing constraints in the LORETA algorithm further result in smoother imaging outcomes. In contrast, At SNR levels of 0 dB, 5 dB, and 10 dB, SBL accurately localizes active sources but relies on point estimation, neglecting the source extents, at an SNR level of -5 dB, the method generates several spurious sources. The SISSY offers accurate localization of source positions; however, it introduces spurious sources around the ground truth, resulting in an imprecise estimation of source extents. DST-CedNet employs a data-driven approach to learn spatiotemporal features of the brain, resulting in enhanced imaging performance. Among the six algorithms, ADMM-ESINet’s reconstructed sources most closely resemble the simulated source in both location and extent.

![](images/df246c57d494a5271bef0f68ee3cb08489ad4cb4052b14cff07f25dbcc4d38dc.jpg)

![](images/df1b18859d4bbb2873f75456843d4f373545295eba2d05c2a9d1b624deb23189.jpg)

![](images/90c9a4a0001e8976c4e6184da1f4680987bd04331936b3a52617e7cadee95039.jpg)

![](images/768fbee33bf011fbcd81c06db9f80c10a9f76d0c75d43382e1c9374b6f3aef0f.jpg)  
Fig. 4. Performance metrics under various SNRs. The figure is the result of 100 Monte-Carlo simulations. Data are shown as the Mean ± SEM (SEM: standard error of the mean).The symbols <sup>∗</sup> and <sup>∗∗</sup> indicate that the corresponding performance metric of ADMM-ESINet is significantly different from those of the compared methods, with $^ { * } p _ { \mathrm { c o r r e c t } } < 0 . 0 5 \ \mathrm { a n d } ^ { * * } p _ { \mathrm { c o r r e c t } } < 0 . 0 1$ , respectively, demonstrating statistical significance at the 5% and 1% levels.

3) Influence of Extents: Figure 6 illustrates the performance metrics across varying source extents. The AUC for SBL declines sharply as the source extent increases, while ADMM-ESINet, SISSY, wMNE, and LORETA show an increasing trend. In terms of source localization error and dispersion (DLE and SD), all methods generally show a reduction as the source extent grows. SBL, constrained by sparsity, offers focused estimations and exhibits a high AUC when the source extent is $5 \ \mathrm { c m ^ { 2 } }$ (with only about three active sources), but provides limited information about the source extent for extended sources. ADMM-ESINet consistently outperforms the other algorithms with the highest AUC $( p < 0 . 0 5 )$ in most scenarios, along with the lowest DLE $( p < 0 . 0 5 )$ and SD $( p < 0 . 0 5 )$ values, except compared to SBL. Although its RMSE $( p < 0 . 0 5 )$ is slightly higher than SBL’s for a source size of $5 \ \mathrm { c m } ^ { 2 } .$ , it remains the lowest in other cases, highlighting its superior capabilities in localization, extent delineation, and capturing temporal dynamics.

4) Influence of Different Spatial Patterns: We assessed ADMM-ESINet’s performance in complex scenarios involving two sources. Despite being trained with single sources, ADMM-ESINet demonstrates strong performance with multiple sources. As shown in Fig. 7, ADMM-ESINet consistently surpasses benchmark algorithms in AUC $( p < 0 . 0 5 )$ across all four cases. It also achieves the lowest DLE $( p <$ 0.05, except SBL) and SD $( p < 0 . 0 5 )$ for source localization and extent estimation. Furthermore, ADMM-ESINet records the lowest RMSE $( p \ < \ 0 . 0 5 )$ in reconstructing the temporal source process compared to the benchmarks.

Figure 8 illustrates an imaging example across four scenarios. SBL successfully detects cortical activities with multiple point sources within the ground truth, though it generates a few spurious sources. While it accurately locates sources, SBL fails to provide information on their extents. In contrast, wMNE and LORETA produce overly dispersed sources that often encompass the entire simulated area, failing to capture precise source locations and extents. DST-CedNet effectively estimates both the locations and extents of sources, but it also generates numerous spurious sources. ADMM-ESINet and SISSY can reconstruct extended sources; however, SISSY tends to overestimate their extents. Overall, ADMM-ESINet provides the most accurate estimations compared to the ground truth in all scenarios.

## B. Results of real data analysis

To validate the practical applications of ADMM-ESINet, we applied the model to analyze two real EEG datasets.

1) Analysis of Public Epilepsy EEG Data: EEG data was collected from a patient with focal fronto-parietal epilepsy who underwent a left frontal tailored resection and remained seizure-free for five years post-surgery. Further details are available at https://neuroimage.usc.edu/brainstorm/ DatasetEpilepsy. This dataset has been extensively analyzed, as reported in [16], [40]. We followed the Brainstorm tutorial to import the subject’s anatomy and create a head model with 1024 sources, a leadfield matrix, and EEG data during epileptic discharges. For our analysis, we used the average spikes from the EEG data during [-39.1, 39.1] ms (0 ms denotes the peak). As shown in Fig. 9, all methods identified active sources in the left frontal lobe. However, wMNE and LORETA, with an $L _ { 2 }$ -norm constraint, produced overly diffuse source reconstructions, complicating the identification of brain regions responsible for seizure-related EEG signals. In contrast, SBL, guided by sparsity constraints, provided precise source estimates but revealed limited information on the extent of the epilepsy and introduced spurious sources. SISSY provided compact estimations in the fronto-parietal region but tended to overestimate the epilepsy area. DST-CedNet struggled to generalize when transitioning from synthetic to real EEG data due to significant differences in characteristics, resulting in poor performance. Conversely, ADMM-ESINet, which combines model-driven approaches with prior constraints, demonstrated superior generalization abilities, yielding estimates that closely matched the actual scenario and accurately identified the location and extent of the epileptic focus. These findings align with clinical observations from [40] and results detailed in [16].

2) Analysis of the Localize-MI Dataset: The Localize-MI dataset is an open resource featuring high-density EEG data from 61 sessions involving 7 subjects with drug-resistant epilepsy, designed for assessing source localization methods [41]. It is available at https://doi.org/10.25493/NXN2-05W. The dataset provides spatial coordinates for stimulating brain contacts, essential for precise electrical current delivery during the presurgical evaluation of patients with drug-resistant epilepsy, establishing the stimulation site as the ground truth. EEG data is collected at the end of this evaluation, capturing signals from 256 channels at a sampling frequency of 8000 Hz. The EEG electrode positions and anatomical landmarks are digitized. We trim the EEG data to a time window of -2 to 2 ms. The cortical source model was imported into Brainstorm, downsampled to 1024, and the corresponding lead field matrix was obtained based on the BEM model.

Fig. 10 depicts the reconstructed results of session 1 of subject 01. Imaging results for other subjects are in the supplementary document due to space limitations. In each imaging result, the green point denotes the ground truth. The activation sources of wMNE and LORETA were highly diffused, covering most of the brain hemisphere. In contrast, the sources estimated by SBL are sparse and focal, with some point sources estimated around the ground truth. SISSY provided precise estimates for the stimulated potentials but had a tendency to overestimate the stimulation sites. DST-CedNet encountered difficulties in generalizing from synthetic data to real EEG due to the synthetic data’s inability to accurately reflect the characteristics of actual brain electrical activity, leading to the generation of numerous spurious sources. ADMM-ESINet’s source reconstruction results are more reasonable in terms of location. To quantitatively assess each ESI algorithm’s performance, we calculated spatial dispersion values defined in [41] across all sessions for each subject, as given in Table I. ADMM-ESINet exhibits the lowest SD values in most cases.

![](images/f0e775b965be4dc35cc9ee4d944ff92f5723efa5b05df409499b05443e22447e.jpg)

Fig. 5. An example of simulated sources and estimated sources from compared algorithms at different SNRs.  
![](images/a61e23dfc68e64b5b62d5f652dc3cec4ffffc3421dac71a823aac04485878e9f.jpg)

![](images/0553c6a29c004aa4330a4aa0500d78eb956b80d8328d4244071b8e5943f65838.jpg)  
Fig. 6. Performance metrics under various extents. The figure is the result of 100 Monte-Carlo simulations. Data are shown as the $\mathsf { M e a n } \pm \mathsf { S E M } .$ The symbols <sup>∗</sup> and <sup>∗∗</sup> indicate that the corresponding performance metric of ADMM-ESINet is significantly different from those of the compared methods, with $^ { * } p _ { \mathrm { c o r r e c t } } < 0 . 0 5 \mathrm { a } \mathrm { \bar { n } d } ^ { * * } p _ { \mathrm { c o r r e c t } } < 0 . 0 1 ,$ respectively, demonstrating statistical significance at the 5% and 1% levels.

## V. DISCUSSION

The ill-posed nature of the ESI problem necessitates physiological or mathematical constraints to limit potential solutions [42].

![](images/432bdae6d637814d8ab4f0affbd419b0c5d5b96ac32544eb204ceb7778dd0ef3.jpg)

![](images/54880fbc29a98898b79ffec3cdcf38fec4b485a89b758851f7e29aa0e1bd8ead.jpg)  
Fig. 7. Performance metrics under various spatial patterns of two extended sources. The figure is the result of 50 Monte-Carlo simulations. Data are shown as the Mean ± SEM.The symbols <sup>∗</sup> and <sup>∗∗</sup> indicate that the corresponding performance metric of ADMM-ESINet is significantly different from those of the compared methods, with $\mathbf { \mathbf { \Psi } } ^ { * } p _ { \mathsf { c o r r e c t } } \ < \ \mathbf { \mathbf { 0 . 0 5 } }$ and $^ { * * } p _ { \mathsf { c o r r e c t } } \ < \ { \bf 0 . 0 1 }$ , respectively, demonstrating statistical significance at the 5% and 1% levels.

Model-driven ESI algorithms incorporate these constraints through regularization terms or prior distributions in a Bayesian framework. Common constraints include the L<sub>2</sub>-norm and sparsity-enforcing methods such as the $L _ { p } .$ -norm $( 0 < p \le 1 )$ , ARD, and generalized Gaussian priors. However, L<sub>2</sub>-norm approaches, like wMNE and LORETA, often yield overly diffused estimates (see Fig. 5 and 8). To improve spatial resolution, sparsity-based methods like SBL assume

case1

case2

![](images/3b0bd03af16834f8416c53fb8e0ba7e4f7cdae0a41157b4dfb7fea7198640057.jpg)

case3

case4

Ground-Truth ADMM-ESINet

SISSY

wMNE

LORETA

SBL

DST-CedNet

Fig. 8. An example of simulated sources and estimated sources from compared algorithms spatial patterns of two extended sources.  
THE SD VALUES OF EACH ALGORITHM FOR ALL SESSIONS OF SEVEN SUBJECTS $( \mathsf { M E A N } \pm \mathsf { S E M } )$ . PERFORMANCE STATISTICAL SIGNIFICANCE LEVEL IS DENOTED BY <sup>∗</sup>p < 0.05 AND <sup>∗∗</sup>p < 0.01 RESPECTIVELY.

<table><tr><td>Subjects</td><td>ADMM-ESINet</td><td>SISSY</td><td>wMNE</td><td>LORETA</td><td>SBL</td><td>DST-CedNet</td></tr><tr><td>sub-01</td><td>36.9±3.7</td><td>30.9±5.4**</td><td>73.8±5.2**</td><td>74.1±7.4**</td><td>31.8±4.9**</td><td>83.3±9.2**</td></tr><tr><td>sub-02</td><td>54.5±0.8</td><td>72.4±1.3*</td><td>82.6±2.3*</td><td>81.9±3.1*</td><td>57.7±2.4</td><td>87.9±4.5*</td></tr><tr><td>sub-03</td><td>52.1±7.2</td><td>55.8±6.1*</td><td>72.1±5.4*</td><td>79.6±3.9*</td><td>55.6±7.5*</td><td>84.8±8.7*</td></tr><tr><td>sub-04</td><td>47.2±27.5</td><td>49.9±23.4</td><td>72.8±5.8*</td><td>85.5±6.1</td><td>52.9±20.9*</td><td>76.1±20.2</td></tr><tr><td>sub-05</td><td>40.9±9.2</td><td>54.1±7.8**</td><td>87.5±1.5**</td><td>86.5±1.1**</td><td>56.7±9.3**</td><td>92.1±13.3**</td></tr><tr><td>sub-06</td><td>43.4±2.0</td><td>46.3±2.1*</td><td>62.7±4.9*</td><td>73.9±6.3*</td><td>46.1±2.2*</td><td>79.8±8.2*</td></tr><tr><td>sub-07</td><td>70.1±15.5</td><td>75.7±16.7</td><td>85.0±7.2</td><td>81.2±6.1</td><td>77.6±17.2</td><td>84.3±16.8</td></tr></table>

![](images/d8f9af32818078ebe3e0e3c62bd71acc0940d488efdab37fd7eda17f30b8e70e.jpg)  
ADMM-ESINet

![](images/0abe92fb4118e90568cbfada0ae91003e4e500cde35b04110e0b4eb7ff2e0229.jpg)

![](images/712dcc7cb5ab7e64d4fe397795ac75bc2d85f3d1fae30b1c41dd4804b229e57c.jpg)

![](images/8a8ba70b7208a7d29abae94cb246471e73fe59211f8f41d1f39c9900a3e0b3bf.jpg)  
SISSY  
LORETA  
wMNE

![](images/8179ca5d274f482597b66e1e642ef32fe144d0286043b7bcd9a185d302e6391c.jpg)  
SBL

![](images/873ff09d73fc8df6296f40e85fa41448375c48a97cb68dd8705f2a73c27e3dc1.jpg)  
DST-CedNet

Fig. 9. Estimated sources for the Brainstorm epilepsy tutorial data.

only a few active sources during cognitive tasks. Nevertheless, these methods struggle to provide information on source extent due to the sparsity constraint in the original source domain, leading to multiplepoint source localization (see Fig. 5 and 8). To estimate both source location and extent, researchers have applied sparsity constraints in spatial transform domains, such as the variation and Laplacian domains. Compared to L -norm methods and sparsity constraints in the original source domain, ESI methods using the transform domain have significantly enhanced the estimation of extended EEG sources.

Model-driven ESI methods directly incorporate our physiological and mathematical understanding of cortical activities as regularizer terms or prior distributions, providing strong interpretability and generalization. However, their effectiveness heavily depends on prior constraints, and determining hyperparameters, such as regularization and prior distribution parameters, is challenging. Typically, estimating cortical sources for each new EEG trial requires several iterations, taking seconds to minutes, which hinders real-time ESI applications.

Deep-learning-based ESI techniques utilize DNNs to project scalp EEG signals onto cortical sources. The DNN parameters are learned from synthetic cortical sources and their corresponding EEG data. Once trained, these models can quickly derive cortical sources from new EEG instances in just a few milliseconds. However, most current deep-learning ESI methods use CNNs and LSTMs to map EEG signals to sources, resulting in a large number of trainable parameters.

![](images/ff69e2f8e222b43a24345da5e19e6991c4284e953e410113a58241a926f05d20.jpg)  
Fig. 10. Estimated sources for session 1 of subject 01 from the Localize-MI dataset.The green point represents the site of the sEEG simulation.

TABLE II  
COMPUTATION TIME FOR EACH TRIAL OF SOURCE RECONSTRUCTION AND THE NUMBER OF NETWORK TRAINABLE PARAMETERS. TIME IS REPRESENTED AS MEAN ± STANDARD DEVIATION

<table><tr><td></td><td>ADMM-ESINet</td><td>DST-CedNet</td><td>wMNE</td><td>LORETA</td><td>SBL</td><td>SISSY</td></tr><tr><td>Time (ms)</td><td>67.6±0.95</td><td>98.5±1.17</td><td>52.8±0.47</td><td>173.1±1.62</td><td>315.1±3.37</td><td>1733.2±26.13</td></tr><tr><td>Number of Parameters</td><td>17934</td><td>313284</td><td>——</td><td>——</td><td>——</td><td>——</td></tr></table>

When the spatiotemporal characteristics of training and test data differ significantly, traditional DNNs for ESI exhibit poor generalization, as shown by the DST-CedNet results in Fig. 8, 9, and 10. Additionally, these models lack interpretability of the estimations.

The proposed ADMM-ESINet is a deep unfolding neural network that unrolls the ADMM iterations of the ESI model based on structured sparsity constraints [15]. ADMM-ESINet, which stacks only six identical blocks from ADMM iterations, has fewer trainable parameters than existing DNNs for ESI. Nonetheless, it outperforms both model-driven and current deep-learning ESI methods. As a purely data-driven ESI approach, it learns both the parameters and the spatial transform operator from training data, unlike model-driven methods. Additionally, the proposed method demonstrates strong generalization, as evidenced by results from simulated and real EEG data analyses (see Fig. 8, 9, and 10). This generalization stems from our understanding of cortical activities encoded by the regularization terms within the ESI model.

To compare the computation time of each ESI method, Table II presents the time taken for a single EEG trial. Deep learningbased ESI methods (ADMM-ESINet and DST-CedNet) require only a forward computation in new EEG trials, resulting in significantly faster source reconstruction than the ADMM-based method (SISSY), which involves multiple iterations. Furthermore, ADMM-ESINet has fewer trainable parameters than DST-CedNet, enabling quicker computations and making it well-suited for applications that demand real-time, high spatial cortical source signals.

In this work, ADMM-ESINet was trained with a coarse cortex featuring 1024 potential sources to minimize training time, but it can be easily adapted for finer cortical models. Unlike conventional deep-learning ESI methods that rely solely on EEG signals, ADMM-ESINet incorporates both EEG signals and the lead-field matrix as inputs. This additional data in the reconstruction layer allows ADMM-ESINet to generate high-resolution brain source signals with only minor adjustments to the existing network architecture. Our future work will involve applying ADMM-ESINet to a finer cortex model to achieve high spatial resolution in source reconstructions.

For simplicity, we used damped Gaussian signals to model the time courses of cortical sources. However, this approach may not adequately capture the complex neurodynamics of actual brain activity, potentially limiting generalization in real EEG analysis. In future work, we will utilize more realistic brain source signals, such as the biophysical models in [18], to train the proposed deep unrolling network. ADMM-ESINet was developed using ADMM iterations with an $L _ { 2 1 }$ norm constraint. However, sparsity-promoting convex penalties based on the $L _ { 1 }$ norm have limitations. They may fail to accurately identify the correct support in highly noisy environments and can also struggle in low noise situations when the lead-field matrix is poorly conditioned. Additionally, convex regularizations tend to systematically underestimate the amplitude of coefficients [43]. In future work, we will develop a deep unrolling network using non-convex prior constraints, such as the $L _ { p }$ norm $( 0 < p < 1 ) .$ , to improve source reconstruction performance. Furthermore, we plan to implement a deep sparse regularizer learning model that adaptively learns data-driven sparse regularizers from the given input data [44].

## VI. CONCLUSION

In this paper, we introduce a deep unfolding network, ADMM-ESINet, based on algorithm unrolling to estimate EEG extended sources. This network, once trained, provides stong generalization lacking in general DNNs and enables real-time source reconstruction within milliseconds, a feature absent in traditional model-driven ESI algorithms. Monte Carlo numerical simulations and real EEG data analyses confirm the effectiveness of our model. Our future research will further apply this model in EEG fine motor imagery or emotion decoding using cortical source signals. In the subsequent phases of our research, we intend to broaden the scope of our methodology by applying it to brain-source-based brain-computer interfaces, with a particular focus on decoding intricate motor imagery and elucidating the intricacies of cortical brain networks. Furthermore, we aspire to extend our approach to the analysis of brain disorders, with particular attention to conditions such as depression and schizophrenia, paving the way for innovative diagnostic and therapeutic insights.

## REFERENCES

[1] B. He, A. Sohrabpour, E. Brown, and Z. Liu, “Electrophysiological source imaging: a noninvasive window to brain dynamics,” Annual Review of Biomedical Engineering, vol. 20, pp. 171–196, 2018.

[2] B. H. Brinkmann, “Technical considerations in eeg source imaging,” Journal of Clinical Neurophysiology, vol. 41, no. 1, pp. 2–7, 2024.

[3] B. He, L. Ding, and A. Sohrabpour, “Electrophysiological mapping and source imaging,” Neural Engineering, pp. 379–413, 2020.

[4] M. S. Ham¨ al¨ ainen and R. J. Ilmoniemi, “Interpreting magnetic fields of¨ the brain: minimum norm estimates,” Medical & Biological Engineering & Computing, vol. 32, pp. 35–42, 1994.

[5] F.-H. Lin, T. Witzel, S. P. Ahlfors, S. M. Stufflebeam, J. W. Belliveau, and M. S. Ham¨ al¨ ainen, “Assessing and improving the spatial accuracy in¨ meg source localization by depth-weighted minimum-norm estimates,” NeuroImage, vol. 31, no. 1, pp. 160–171, 2006.

[6] S. Dattola, F. C. Morabito, N. Mammone, and F. La Foresta, “Findings about LORETA applied to high-density EEG—a review,” Electronics, vol. 9, no. 4, p. 660, 2020.

[7] R. D. Pascual-Marqui, C. M. Michel, and D. Lehmann, “Low resolution electromagnetic tomography: a new method for localizing electrical activity in the brain,” International Journal ofpsychophysiology, vol. 18, no. 1, pp. 49–65, 1994.

[8] R. Grech, T. Cassar, J. Muscat, K. P. Camilleri, S. G. Fabri, M. Zervakis, P. Xanthopoulos, V. Sakkalis, and B. Vanrumste, “Review on solving the inverse problem in EEG source analysis,” Journal of Neuroengineering and Rehabilitation, vol. 5, pp. 1–33, 2008.

[9] H. Becker, L. Albera, P. Comon, R. Gribonval, F. Wendling, and I. Merlet, “Brain-source imaging: From sparse to tensor models,” IEEE Signal Processing Magazine, vol. 32, no. 6, pp. 100–112, 2015.

[10] L. Ding and B. He, “Sparse source imaging in electroencephalography with accurate field modeling,” Human Brain Mapping, vol. 29, no. 9, pp. 1053–1067, 2008.

[11] D. Wipf and S. Nagarajan, “A unified Bayesian framework for MEG/EEG source imaging,” NeuroImage, vol. 44, no. 3, pp. 947–966, 2009.

[12] W. Wu, S. Nagarajan, and Z. Chen, “Bayesian Machine Learning: EEG/MEG signal processing measurements,” IEEE Signal Processing Magazine, vol. 33, no. 1, pp. 14–36, 2015.

[13] C. Cai, A. Hashemi, M. Diwakar, S. Haufe, K. Sekihara, and S. S. Nagarajan, “Robust estimation of noise for electromagnetic brain imaging with the champagne algorithm,” NeuroImage, vol. 225, p. 117411, 2021.

[14] D. P. Wipf, J. P. Owen, H. T. Attias, K. Sekihara, and S. S. Nagarajan, “Robust bayesian estimation of the location, orientation, and time course of multiple correlated neural sources using meg,” NeuroImage, vol. 49, no. 1, pp. 641–655, 2010.

[15] H. Becker, L. Albera, P. Comon, J.-C. Nunes, R. Gribonval, J. Fleureau, P. Guillotel, and I. Merlet, “Sissy: An efficient and automatic algorithm for the analysis of eeg sources based on structured sparsity,” NeuroImage, vol. 157, pp. 157–172, 2017.

[16] A. Sohrabpour, Y. Lu, G. Worrell, and B. He, “Imaging brain source extent from EEG/MEG by means of an iteratively reweighted edge sparsity minimization (IRES) strategy,” NeuroImage, vol. 142, pp. 27– 42, 2016.

[17] K. Liu, Z. L. Yu, W. Wu, Z. Gu, and Y. Li, “Imaging brain extended sources from EEG/MEG based on variation sparsity using automatic relevance determination,” Neurocomputing, vol. 389, pp. 132–145, 2020.

[18] R. Sun, A. Sohrabpour, G. A. Worrell, and B. He, “Deep neural networks constrained by neural mass models improve electrophysiological source imaging of spatiotemporal brain dynamics,” Proceedings of the National Academy of Sciences, vol. 119, no. 31, p. e2201128119, 2022.

[19] G. Huang, K. Liu, J. Liang, C. Cai, Z. H. Gu, F. Qi, Y. Li, Z. L. Yu, and W. Wu, “Electromagnetic source imaging via a data-synthesis-based convolutional encoder–decoder network,” IEEE Transactions on Neural Networks and Learning Systems, 2022.

[20] J. C. Bore, P. Li, L. Jiang, W. M. Ayedh, C. Chen, D. J. Harmah, D. Yao, Z. Cao, and P. Xu, “A long short-term memory network for sparse spatiotemporal EEG source imaging,” IEEE Transactions on Medical Imaging, vol. 40, no. 12, pp. 3787–3800, 2021.

[21] E. Ghadimi, A. Teixeira, I. Shames, and M. Johansson, “Optimal parameter selection for the alternating direction method of multipliers (ADMM): Quadratic problems,” IEEE Transactions on Automatic Control, vol. 60, no. 3, pp. 644–658, 2014.

[22] B. An, S. Wang, F. Qin, Z. Zhao, R. Yan, and X. Chen, “Adversarial algorithm unrolling network for interpretable mechanical anomaly detection,” IEEE Transactions on Neural Networks and Learning Systems, 2023.

[23] V. Monga, Y. Li, and Y. C. Eldar, “Algorithm unrolling: Interpretable, efficient deep learning for signal and image processing,” IEEE Signal Processing Magazine, vol. 38, no. 2, pp. 18–44, 2021.

[24] Y. Yang, J. Sun, H. Li, and Z. Xu, “ADMM-CSNet: A deep learning approach for image compressive sensing,” IEEE Transactions on Pattern Analysis and Machine Intelligence, vol. 42, no. 3, pp. 521–538, 2018.

[25] J. G. Samuelsson, N. Peled, F. Mamashli, J. Ahveninen, and M. S. Ham¨ al¨ ainen, “Spatial fidelity of MEG/EEG source estimates: A general¨ evaluation approach,” NeuroImage, vol. 224, p. 117430, 2021.

[26] T. Erdbrugger, A. Westhoff, M. H ¨ oltershinken, J.-O. Radecke,¨ Y. Buschermohle, A. Buyx, F. Wallois, S. Pursiainen, J. Gross, R. Lencer¨ et al., “CutFEM forward modeling for EEG source analysis,” Frontiers in Human Neuroscience, vol. 17, 2023.

[27] B. He, T. Musha, Y. Okamoto, S. Homma, Y. Nakajima, and T. Sato, “Electric dipole tracing in the brain by means of the boundary element method and its accuracy,” IEEE Transactions on Biomedical Engineering, no. 6, pp. 406–414, 1987.

[28] W. Ou, M. S. Ham¨ al¨ ainen, and P. Golland, “A distributed spatio-temporal¨ eeg/meg inverse solver,” NeuroImage, vol. 44, no. 3, pp. 932–946, 2009.

[29] L. Ding, “Reconstructing cortical current density by exploring sparseness in the transform domain,” Physics in Medicine & Biology, vol. 54, no. 9, p. 2683, 2009.

[30] Y. Yang, J. Sun, H. Li, and Z. Xu, “Deep admm-net for compressive sensing mri,” in Proceedings of the 30th international conference on neural information processing systems, 2016, pp. 10–18.

[31] A. Gramfort, M. Kowalski, and M. Ham¨ al¨ ainen, “Mixed-norm estimates¨ for the m/eeg inverse problem using accelerated gradient methods,” Physics in Medicine & Biology, vol. 57, no. 7, p. 1937, 2012.

[32] F. Tadel, S. Baillet, J. C. Mosher, D. Pantazis, and R. M. Leahy, “Brainstorm: A user-friendly application for MEG/EEG analysis,” p. 879716, 2011.

[33] A. Gramfort, T. Papadopoulo, E. Olivi, and M. Clerc, “OpenMEEG: opensource software for quasistatic bioelectromagnetics,” Biomedical Engineering Online, vol. 9, pp. 1–20, 2010.

[34] C. Grova, J. Daunizeau, J.-M. Lina, C. G. Benar, H. Benali, and´ J. Gotman, “Evaluation of EEG localization methods using realistic simulations of interictal spikes,” Neuroimage, vol. 29, no. 3, pp. 734– 753, 2006.

[35] O. Hauk, D. G. Wakeman, and R. Henson, “Comparison of noisenormalized minimum norm estimates for MEG analysis using multiple resolution metrics,” NeuroImage, vol. 54, no. 3, pp. 1966–1974, 2011.

[36] W. Wu, Q. J. Wu, W. Sun, Y. Yang, X. Yuan, W.-L. Zheng, and B.- L. Lu, “A regression method with subnetwork neurons for vigilance estimation using EOG and EEG,” IEEE Transactions on Cognitive and Developmental Systems, vol. 13, no. 1, pp. 209–222, 2018.

[37] K. Liu, Z. L. Yu, W. Wu, Z. Gu, Y. Li, and S. Nagarajan, “Variation sparse source imaging based on conditional mean for electromagnetic extended sources,” Neurocomputing, vol. 313, pp. 96–110, 2018.

[38] P. E. McKight and J. Najab, “Kruskal-wallis test,” The corsini encyclopedia of psychology, pp. 1–1, 2010.

[39] N. Otsu et al., “A threshold selection method from gray-level histograms,” Automatica, vol. 11, no. 285-296, pp. 23–27, 1975.

[40] M. Dumpelmann, T. Ball, and A. Schulze-Bonhage, “sLORETA allows¨ reliable distributed source reconstruction based on subdural strip and grid recordings,” Human Brain Mapping, vol. 33, no. 5, pp. 1172–1188, 2012.

[41] E. Mikulan, S. Russo, S. Parmigiani, S. Sarasso, F. M. Zauli, A. Rubino, P. Avanzini, A. Cattani, A. Sorrentino, S. Gibbs et al., “Simultaneous human intracerebral stimulation and HD-EEG, ground-truth for source localization methods,” Scientific Data, vol. 7, no. 1, p. 127, 2020.

[42] F. G. Awan, O. Saleem, and A. Kiran, “Recent trends and advances in solving the inverse problem for EEG source localization,” Inverse Problems in Science and Engineering, vol. 27, no. 11, pp. 1521–1536, 2019.

[43] Y. Bekhti, F. Lucka, J. Salmon, and A. Gramfort, “A hierarchical bayesian perspective on majorization-minimization for non-convex sparse regression: application to M/EEG source imaging,” Inverse Problems, vol. 34, no. 8, p. 085010, JUN 2018.

[44] S. Wang, Z. Chen, S. Du, and Z. Lin, “Learning deep sparse regularizers with applications to multi-view clustering and semi-supervised classification,” IEEE Transactions on Pattern Analysis and Machine Intelligence, vol. 44, no. 9, pp. 5042–5055, 2022.